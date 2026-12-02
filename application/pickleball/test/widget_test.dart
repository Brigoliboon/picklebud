import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'package:pickleball/core/frame_stream_client.dart';
import 'package:pickleball/core/rest_client.dart';
import 'package:pickleball/core/sidecar.dart';
import 'package:pickleball/features/video_feed/video_feed_page.dart';
import 'package:pickleball/main.dart';
import 'package:pickleball/theme/app_theme.dart';

class _NoopSidecarManager extends SidecarManager {
  _NoopSidecarManager() : super();

  @override
  Future<void> launch() async {}

  @override
  Future<void> shutdown() async {}
}

RestClient _healthyClient() {
  return RestClient(
    baseUrl: 'http://test.local',
    httpClient: MockClient((request) async {
      switch (request.url.path) {
        case '/health':
          return http.Response('{"status":"ok"}', 200);
        case '/video/sources':
          return http.Response('{"cameras":[0,1,2]}', 200);
        case '/video/samples':
          return http.Response('{"samples":["/srv/sample1.mp4","/srv/sample2.mp4"]}', 200);
        case '/video/status':
          return http.Response('{"connected":true,"width":1280,"height":720}', 200);
        case '/video/connect':
          return http.Response(
            jsonEncode({
              'connected': true,
              'kind': request.body.contains('file') ? 'file' : 'camera',
              'source': request.body.contains('file') ? '/tmp/video.mp4' : '0',
              'width': 1280,
              'height': 720,
              'fps': 29.97,
              'frame_count': null,
            }),
            200,
          );
        case '/video/disconnect':
          return http.Response('{"disconnected":true}', 200);
        default:
          return http.Response('{"detail":"not found"}', 404);
      }
    }),
  );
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

RestClient _countingClient(
  Map<String, int> calls, {
  Future<http.Response> Function()? sources,
}) {
  return RestClient(
    baseUrl: 'http://test.local',
    httpClient: MockClient((request) async {
      final path = request.url.path;
      calls[path] = (calls[path] ?? 0) + 1;
      switch (path) {
        case '/health':
          return http.Response('{"status":"ok"}', 200);
        case '/video/sources':
          return sources != null
              ? sources()
              : http.Response('{"cameras":[0,1]}', 200);
        case '/video/samples':
          return http.Response('{"samples":[]}', 200);
        case '/video/connect':
          return http.Response(
            jsonEncode({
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
        default:
          return http.Response('{"detail":"not found"}', 404);
      }
    }),
  );
}

Future<void> _pumpApp(WidgetTester tester, {RestClient? restClient}) async {
  tester.view.physicalSize = const Size(1440, 900);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(MaterialApp(
    theme: AppTheme.dark,
    home: VideoFeedPage(
      restClient: restClient ?? _healthyClient(),
      sidecarManager: _NoopSidecarManager(),
    ),
  ));
}

void main() {
  testWidgets('app shell shows sidecar connected after health poll', (tester) async {
    await _pumpApp(tester);

    expect(find.text('Sidecar · Disconnected'), findsOneWidget);
    expect(find.text('Waiting for sidecar…'), findsOneWidget);

    await tester.pump(const Duration(seconds: 3));
    await tester.pump();

    expect(find.text('Sidecar · Connected'), findsOneWidget);
    expect(find.text('Connect Source'), findsOneWidget);

    await tester.pumpWidget(const SizedBox());
  });

testWidgets('camera dropdown reflects backend camera list', (tester) async {
    await _pumpApp(tester);
    await tester.pump(const Duration(seconds: 3));
    await tester.pump();

    await tester.tap(find.text('Connect Source'));
    await tester.pump();
    await tester.pump();

    expect(find.textContaining('1280x720'), findsWidgets);
    expect(find.textContaining('Starting preview'), findsOneWidget);

await tester.pumpWidget(const SizedBox());
  });

  testWidgets('switching to video file source shows file field', (tester) async {
    await _pumpApp(tester);

    await tester.tap(find.text('Video File'));
    await tester.pumpAndSettle(const Duration(milliseconds: 200));

    expect(find.text('Video file path'), findsOneWidget);
    expect(find.text('Browse'), findsOneWidget);

    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('sample video chips fill the file path', (tester) async {
    await _pumpApp(tester);
    await tester.pump(const Duration(seconds: 3));
    await tester.pump();

    await tester.tap(find.text('Video File'));
    await tester.pumpAndSettle(const Duration(milliseconds: 200));

    expect(find.text('sample1.mp4'), findsOneWidget);
    expect(find.text('sample2.mp4'), findsOneWidget);

    await tester.tap(find.text('sample1.mp4'));
    await tester.pumpAndSettle();

    expect(
      find.widgetWithText(TextField, '/srv/sample1.mp4'),
      findsOneWidget,
    );

    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('PickleballApp shell renders', (tester) async {
    tester.view.physicalSize = const Size(1440, 900);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(PickleballApp(
      restClient: _healthyClient(),
      sidecarManager: _NoopSidecarManager(),
    ));

    expect(find.text('Pickleball Court Analysis'), findsOneWidget);
    expect(find.text('Video Source'), findsOneWidget);

    // Drop the page to dispose timers.
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('health ticks do not list cameras every time', (tester) async {
    final calls = <String, int>{};
    await _pumpApp(tester, restClient: _countingClient(calls));

    for (var i = 0; i < 5; i++) {
      await tester.pump(const Duration(seconds: 3));
      await tester.pump();
    }
    expect(calls['/health'], 5);
    expect(calls['/video/sources'], 1);
    expect(calls['/video/samples'], 1);

    // Switching to the camera source is an explicit reason to look again.
    await tester.tap(find.text('Video File'));
    await tester.pump();
    await tester.tap(find.text('Camera'));
    await tester.pump();
    await tester.pump();
    expect(calls['/video/sources'], 2);

    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('badge updates while /video/sources hangs and probes never overlap',
      (tester) async {
    final calls = <String, int>{};
    final hang = Completer<http.Response>();
    await _pumpApp(
      tester,
      restClient: _countingClient(calls, sources: () => hang.future),
    );

    await tester.pump(const Duration(seconds: 3));
    await tester.pump();
    // Health answered; the camera list is still pending, but the badge is up.
    expect(find.text('Sidecar · Connected'), findsOneWidget);
    expect(calls['/video/sources'], 1);

    // Further ticks keep polling health and do not start a second probe.
    await tester.pump(const Duration(seconds: 3));
    await tester.pump();
    expect(calls['/health'], 2);
    expect(calls['/video/sources'], 1);
    expect(find.text('Sidecar · Connected'), findsOneWidget);

    hang.complete(http.Response('{"cameras":[0]}', 200));
    await tester.pump(const Duration(seconds: 6));
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('starting a new stream closes the previous stream client',
      (tester) async {
    final log = <String>[];
    final calls = <String, int>{};
    tester.view.physicalSize = const Size(1440, 900);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(MaterialApp(
      theme: AppTheme.dark,
      home: VideoFeedPage(
        restClient: _countingClient(calls),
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
    expect(log, ['preview:connect']);

    // Connecting again starts a second preview; the first must be closed.
    await tester.tap(find.text('Connect Source'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));
    expect(log.where((e) => e == 'preview:connect').length, 2);
    expect(log.where((e) => e == 'preview:disconnect').length, 1);

    await tester.pump(const Duration(seconds: 4));
    await tester.pumpWidget(const SizedBox());
  });
}
