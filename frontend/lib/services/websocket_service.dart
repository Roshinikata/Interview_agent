import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:web_socket_channel/web_socket_channel.dart';

import '../models/interview_models.dart';

/// WebSocket service for real-time communication with the backend
class WebSocketService {
  static const String _baseWsUrl = 'ws://localhost:8000/ws';

  WebSocketChannel? _channel;
  String? _sessionId;
  bool _isConnected = false;

  final StreamController<WebSocketMessage> _messageController =
      StreamController<WebSocketMessage>.broadcast();

  final StreamController<Uint8List> _audioController =
      StreamController<Uint8List>.broadcast();

  final StreamController<bool> _connectionController =
      StreamController<bool>.broadcast();

  Stream<WebSocketMessage> get messageStream => _messageController.stream;
  Stream<Uint8List> get audioStream => _audioController.stream;
  Stream<bool> get connectionStream => _connectionController.stream;

  bool get isConnected => _isConnected;
  String? get sessionId => _sessionId;

  /// Connect to WebSocket server
  Future<bool> connect(String sessionId) async {
    try {
      _sessionId = sessionId;
      final uri = Uri.parse('$_baseWsUrl/$sessionId');

      _channel = WebSocketChannel.connect(uri);

      _channel!.stream.listen(
        _handleMessage,
        onError: _handleError,
        onDone: _handleDone,
      );

      _isConnected = true;
      _connectionController.add(true);

      return true;
    } catch (e) {
      print('WebSocket connection error: $e');
      _isConnected = false;
      _connectionController.add(false);
      return false;
    }
  }

  /// Disconnect from WebSocket server
  void disconnect() {
    _channel?.sink.close();
    _channel = null;
    _isConnected = false;
    _sessionId = null;
    _connectionController.add(false);
  }

  /// Send text message
  void sendText(String text) {
    _sendMessage({
      'type': 'text',
      'data': {'text': text},
    });
  }

  /// Send audio data (complete recording)
  void sendAudio() {
    _sendMessage({
      'type': 'audio',
      'data': {},
    });
  }

  /// Send audio chunk (streaming)
  void sendAudioChunk(Uint8List chunk) {
    _sendMessage({
      'type': 'audio_chunk',
      'data': {'audio': base64Encode(chunk)},
    });
  }

  /// Signal end of audio stream
  void sendAudioEnd() {
    _sendMessage({
      'type': 'audio_end',
      'data': {},
    });
  }

  /// Send interrupt signal
  void sendInterrupt() {
    _sendMessage({
      'type': 'interrupt',
      'data': {},
    });
  }

  /// Send resume file
  void sendResume(Uint8List content, String filename) {
    _sendMessage({
      'type': 'resume',
      'data': {
        'content': base64Encode(content),
        'filename': filename,
      },
    });
  }

  /// Start interview
  void startInterview() {
    _sendMessage({
      'type': 'start',
      'data': {},
    });
  }

  /// Skip current round
  void skipRound() {
    _sendMessage({
      'type': 'skip_round',
      'data': {},
    });
  }

  /// Send raw bytes (for audio streaming)
  void sendBytes(Uint8List bytes) {
    if (_channel != null && _isConnected) {
      _channel!.sink.add(bytes);
    }
  }

  void _sendMessage(Map<String, dynamic> message) {
    if (_channel != null && _isConnected) {
      _channel!.sink.add(jsonEncode(message));
    }
  }

  void _handleMessage(dynamic data) {
    try {
      if (data is String) {
        final json = jsonDecode(data) as Map<String, dynamic>;
        final message = WebSocketMessage.fromJson(json);

        // Handle audio chunks separately
        if (message.type == 'audio_chunk' && message.data != null) {
          final audioData = message.data['data'] ?? message.data;
          if (audioData is String) {
            final bytes = base64Decode(audioData);
            _audioController.add(Uint8List.fromList(bytes));
          }
        } else {
          _messageController.add(message);
        }
      } else if (data is List<int>) {
        // Binary audio data
        _audioController.add(Uint8List.fromList(data));
      }
    } catch (e) {
      print('Message parse error: $e');
    }
  }

  void _handleError(dynamic error) {
    print('WebSocket error: $error');
    _isConnected = false;
    _connectionController.add(false);
  }

  void _handleDone() {
    print('WebSocket connection closed');
    _isConnected = false;
    _connectionController.add(false);
  }

  /// Dispose resources
  void dispose() {
    disconnect();
    _messageController.close();
    _audioController.close();
    _connectionController.close();
  }
}
