import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:pickleball/core/frame_stream_client.dart';
import 'package:pickleball/core/rest_client.dart';
import 'package:pickleball/core/sidecar.dart';
import 'package:pickleball/features/setup/court_calibration.dart';
import 'package:pickleball/features/video_feed/video_feed_page.dart';
import 'package:pickleball/theme/app_theme.dart';

class _NoopSidecarManager extends SidecarManager {
  _NoopSidecarManager() : super();

  @override
  Future<void> launch() async {}

  @override
  Future<void> shutdown() async {}
}

class _FakeStreamClient extends FrameStreamClient {
  _FakeStreamClient(this.preview, this.log);
  final bool preview;
  final List<String> log;

  @override
  Stream<AnalyzedFrame> connect() {
    log.add('${preview ? 'preview' : 'frames'}:connect');
    return StreamController<AnalyzedFrame>().stream;
  }

  @override
  Future<void> disconnect() async {
    log.add('${preview ? 'preview' : 'frames'}:disconnect');
  }
}

Future<List<String>> _pumpPartialDetection(WidgetTester tester) async {
  tester.view.physicalSize = const Size(1440, 900);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);
  final log = <String>[];
  final rest = RestClient(
    baseUrl: 'http://test.local',
    httpClient: MockClient((request) async {
      switch (request.url.path) {
        case '/health':
          return http.Response('{"status":"ok"}', 200);
        case '/video/sources':
          return http.Response('{"cameras":[0]}', 200);
        case '/video/samples':
          return http.Response('{"samples":[]}', 200);
        case '/video/connect':
          return http.Response(
            const JsonEncoder().convert({
              'connected': true,
              'kind': 'camera',
              'source': '0',
              'width': 1280,
              'height': 720,
              'fps': 30.0,
              'frame_count': null,
            }),
            200,
          );
        case '/setup/snapshot':
          return http.Response.bytes([0xFF, 0xD8, 0xFF, 0xD9], 200);
        case '/setup/detect-court':
          return http.Response(
            const JsonEncoder().convert({
              'court_ready': false,
              'corners': [],
              'points': [
                [100, 100],
                [200, 100],
                [100, 200],
              ],
              'width': 1280,
              'height': 720,
            }),
            200,
          );
        default:
          return http.Response('{"detail":"not found"}', 404);
      }
    }),
  );
  addTearDown(rest.close);
  await tester.pumpWidget(MaterialApp(
    theme: AppTheme.dark,
    home: VideoFeedPage(
      restClient: rest,
      sidecarManager: _NoopSidecarManager(),
      streamClientFactory: ({required bool preview}) =>
          _FakeStreamClient(preview, log),
    ),
  ));
  await tester.pump(const Duration(seconds: 3));
  await tester.pump();
  await tester.tap(find.text('Connect Source'));
  await tester.pump();
  await tester.pump();
  await tester.tap(find.text('1 · Detect Court'));
  for (var i = 0; i < 10; i++) {
    await tester.pump(const Duration(milliseconds: 100));
  }
  expect(find.text('Court not fully visible'), findsOneWidget);
  return log;
}

void main() {
  test('confirmCourt() posts 4 corners and parses calibrated', () async {
    final client = RestClient(
      httpClient: MockClient((req) async {
        expect(req.url.path, '/setup/confirm-court');
        final body = const JsonDecoder().convert(req.body);
        expect((body['corners'] as List), hasLength(4));
        return http.Response('{"status":"calibrated"}', 200,
            headers: {'content-type': 'application/json'});
      }),
      baseUrl: 'http://test.local',
    );
    await expectLater(
      client.confirmCourt(const [
        CourtPoint(x: 10, y: 10),
        CourtPoint(x: 100, y: 10),
        CourtPoint(x: 100, y: 100),
        CourtPoint(x: 10, y: 100),
      ]),
      completes,
    );
  });

  testWidgets('calibrator renders 4 draggable handles', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: SizedBox(
            width: 400,
            height: 300,
            child: CourtCalibrationOverlay(
              initialCorners: const [
                Offset(10, 10),
                Offset(100, 10),
                Offset(100, 100),
                Offset(10, 100),
              ],
            ),
          ),
        ),
      ),
    );
    for (var i = 0; i < 4; i++) {
      expect(find.byKey(ValueKey('court-handle-$i')), findsOneWidget);
    }
  });

  testWidgets('dragging a handle updates corners', (tester) async {
    List<Offset>? latest;
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: SizedBox(
            width: 400,
            height: 300,
            child: CourtCalibrationOverlay(
              initialCorners: const [
                Offset(10, 10),
                Offset(100, 10),
                Offset(100, 100),
                Offset(10, 100),
              ],
              onChanged: (corners) => latest = corners,
            ),
          ),
        ),
      ),
    );
    await tester.drag(
        find.byKey(const ValueKey('court-handle-0')), const Offset(20, 15));
    await tester.pump();
    expect(latest, isNotNull);
    expect(latest![0].dx, closeTo(30, 1.0));
    expect(latest![0].dy, closeTo(25, 1.0));
  });


  testWidgets('dragging a handle through the parent viewport keeps the gesture',
      (tester) async {
    tester.view.physicalSize = const Size(1440, 900);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.reset);
    // Valid 8x8 PNG. Image.memory must decode so the overlay can lay out.
    const png = [
      137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0, 13, 73, 72, 68, 82, 0, 0, 0, 8,
      0, 0, 0, 8, 8, 2, 0, 0, 0, 75, 109, 41, 220, 0, 0, 0, 17, 73, 68, 65, 84,
      120, 218, 99, 248, 207, 192, 128, 21, 49, 12, 45, 9, 0, 40, 255, 63, 193,
      206, 119, 200, 79, 0, 0, 0, 0, 73, 69, 78, 68, 174, 66, 96, 130,
    ];
    final rest = RestClient(
      baseUrl: 'http://test.local',
      httpClient: MockClient((request) async {
        switch (request.url.path) {
          case '/health':
            return http.Response('{"status":"ok"}', 200);
          case '/video/sources':
            return http.Response('{"cameras":[0]}', 200);
          case '/video/samples':
            return http.Response('{"samples":[]}', 200);
          case '/video/connect':
            return http.Response(
              const JsonEncoder().convert({
                'connected': true,
                'kind': 'camera',
                'source': '0',
                'width': 1280,
                'height': 720,
                'fps': 30.0,
                'frame_count': null,
              }),
              200,
            );
          case '/video/disconnect':
            return http.Response('{"disconnected":true}', 200);
          case '/setup/snapshot':
            return http.Response.bytes(png, 200,
                headers: {'content-type': 'image/png'});
          case '/setup/detect-court':
            return http.Response(
              const JsonEncoder().convert({
                'court_ready': true,
                'corners': [],
                'points': [
                  [100, 100],
                  [400, 100],
                  [400, 300],
                  [100, 300],
                ],
                'width': 1280,
                'height': 720,
              }),
              200,
            );
          default:
            return http.Response('{"detail":"not found"}', 404);
        }
      }),
    );
    addTearDown(rest.close);
    await tester.pumpWidget(MaterialApp(
      theme: AppTheme.dark,
      home: VideoFeedPage(
        restClient: rest,
        sidecarManager: _NoopSidecarManager(),
      ),
    ));
    await tester.pump(const Duration(seconds: 3));
    await tester.pump();

    await tester.tap(find.text('Connect Source'));
    await tester.pump();
    await tester.pump();

    await tester.tap(find.text('1 · Detect Court'));
    for (var i = 0; i < 10; i++) {
      await tester.pump(const Duration(milliseconds: 100));
    }

    const handle = ValueKey('court-handle-0');
    expect(find.byKey(handle), findsOneWidget);
    final start = tester.getCenter(find.byKey(handle));
    // Many pan updates through the parent, which rebuilds on every move.
    await tester.timedDrag(
        find.byKey(handle), const Offset(80, 40), const Duration(milliseconds: 300));
    await tester.pump();
    expect(find.byKey(handle), findsOneWidget);
    final end = tester.getCenter(find.byKey(handle));
    expect(end.dx - start.dx, closeTo(80, 3));
    expect(end.dy - start.dy, closeTo(40, 3));

    await tester.pump(const Duration(seconds: 4));
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('partial detection shows reposition dialog, no guessed corners',
      (tester) async {
    tester.view.physicalSize = const Size(1440, 900);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.reset);
    final rest = RestClient(
      baseUrl: 'http://test.local',
      httpClient: MockClient((request) async {
        switch (request.url.path) {
          case '/health':
            return http.Response('{"status":"ok"}', 200);
          case '/video/sources':
            return http.Response('{"cameras":[0]}', 200);
          case '/video/samples':
            return http.Response('{"samples":[]}', 200);
          case '/video/connect':
            return http.Response(
              const JsonEncoder().convert({
                'connected': true,
                'kind': 'camera',
                'source': '0',
                'width': 1280,
                'height': 720,
                'fps': 30.0,
                'frame_count': null,
              }),
              200,
            );
          case '/video/disconnect':
            return http.Response('{"disconnected":true}', 200);
          case '/setup/snapshot':
            return http.Response.bytes([0xFF, 0xD8, 0xFF, 0xD9], 200);
          case '/setup/detect-court':
            // Only 3 of 4 corners visible.
            return http.Response(
              const JsonEncoder().convert({
                'court_ready': false,
                'corners': [],
                'points': [
                  [100, 100],
                  [200, 100],
                  [100, 200],
                ],
                'width': 1280,
                'height': 720,
              }),
              200,
            );
          default:
            return http.Response('{"detail":"not found"}', 404);
        }
      }),
    );
    addTearDown(rest.close);
    await tester.pumpWidget(MaterialApp(
      theme: AppTheme.dark,
      home: VideoFeedPage(
        restClient: rest,
        sidecarManager: _NoopSidecarManager(),
      ),
    ));
    await tester.pump(const Duration(seconds: 3));
    await tester.pump();

    await tester.tap(find.text('Connect Source'));
    await tester.pump();
    await tester.pump();

    await tester.tap(find.text('1 · Detect Court'));
    // Bounded pumps: the flow is non-blocking, and pumpAndSettle would hang
    // on the detached stream-close timeout timer (fires at 3s, harmless).
    for (var i = 0; i < 10; i++) {
      await tester.pump(const Duration(milliseconds: 100));
    }

    expect(find.text('Court not fully visible'), findsOneWidget);
    expect(find.textContaining('3 of 4'), findsOneWidget);
    // No calibrator and no confirmable state.
    expect(find.byKey(const ValueKey('court-handle-0')), findsNothing);

    // Let the detached stream-close timeout elapse so no timer is pending.
    await tester.pump(const Duration(seconds: 4));

    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('Back to preview restarts the preview stream', (tester) async {
    final log = await _pumpPartialDetection(tester);
    // Connect started a preview; Detect Court stopped it.
    expect(log.where((e) => e == 'preview:connect').length, 1);
    expect(log.where((e) => e == 'preview:disconnect').length, 1);

    await tester.tap(find.text('Back to preview'));
    for (var i = 0; i < 5; i++) {
      await tester.pump(const Duration(milliseconds: 100));
    }
    expect(find.text('Court not fully visible'), findsNothing);
    expect(log.where((e) => e == 'preview:connect').length, 2);

    await tester.pump(const Duration(seconds: 4));
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('Retry detect does not restart the preview', (tester) async {
    final log = await _pumpPartialDetection(tester);

    await tester.tap(find.text('Retry detect'));
    for (var i = 0; i < 10; i++) {
      await tester.pump(const Duration(milliseconds: 100));
    }
    // Detect ran again and shows the dialog again; no preview was started.
    expect(find.text('Court not fully visible'), findsOneWidget);
    expect(log.where((e) => e == 'preview:connect').length, 1);

    await tester.pump(const Duration(seconds: 4));
    await tester.pumpWidget(const SizedBox());
  });
}
