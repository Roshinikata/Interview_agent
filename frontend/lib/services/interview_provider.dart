import 'dart:async';
import 'dart:typed_data';

import 'package:flutter/foundation.dart';
import 'package:uuid/uuid.dart';

import '../models/interview_models.dart';
import 'api_service.dart';
import 'voice_service.dart';
import 'websocket_service.dart';

/// Provider for managing interview state
class InterviewProvider extends ChangeNotifier {
  final ApiService _apiService = ApiService();
  final WebSocketService _wsService = WebSocketService();
  final VoiceService _voiceService = VoiceService();

  String? _sessionId;
  InterviewState _currentState = InterviewState.greeting;
  AgentStatus _agentStatus = AgentStatus.idle;
  InputMode _inputMode = InputMode.voice;
  RoundInfo? _roundInfo;
  FinalScore? _finalScore;
  bool _showResumeUpload = false;
  bool _isConnected = false;
  bool _isInitialized = false;

  final List<ChatMessage> _messages = [];
  StreamSubscription? _wsSubscription;
  StreamSubscription? _audioSubscription;
  StreamSubscription? _connectionSubscription;

  // Getters
  String? get sessionId => _sessionId;
  InterviewState get currentState => _currentState;
  AgentStatus get agentStatus => _agentStatus;
  InputMode get inputMode => _inputMode;
  RoundInfo? get roundInfo => _roundInfo;
  FinalScore? get finalScore => _finalScore;
  bool get showResumeUpload => _showResumeUpload;
  bool get isConnected => _isConnected;
  bool get isInitialized => _isInitialized;
  List<ChatMessage> get messages => List.unmodifiable(_messages);
  VoiceService get voiceService => _voiceService;

  /// Initialize the interview
  Future<bool> initialize() async {
    try {
      // Initialize voice service
      await _voiceService.initialize();

      // Create session
      _sessionId = await _apiService.createSession();
      if (_sessionId == null) {
        return false;
      }

      // Connect WebSocket
      final connected = await _wsService.connect(_sessionId!);
      if (!connected) {
        return false;
      }

      // Set up listeners
      _setupListeners();

      _isConnected = true;
      _isInitialized = true;
      notifyListeners();

      return true;
    } catch (e) {
      print('Initialize error: $e');
      return false;
    }
  }

  void _setupListeners() {
    // WebSocket message listener
    _wsSubscription = _wsService.messageStream.listen(_handleWebSocketMessage);

    // Audio stream listener
    _audioSubscription = _wsService.audioStream.listen((chunk) {
      _voiceService.addAudioChunk(chunk);
    });

    // Connection state listener
    _connectionSubscription = _wsService.connectionStream.listen((connected) {
      _isConnected = connected;
      notifyListeners();
    });
  }

  void _handleWebSocketMessage(WebSocketMessage message) {
    switch (message.type) {
      case 'text':
        _handleTextMessage(message.data);
        break;
      case 'state_update':
        _handleStateUpdate(message.data);
        break;
      case 'upload_request':
        _handleUploadRequest(message.data);
        break;
      case 'speaking':
        _agentStatus = AgentStatus.speaking;
        notifyListeners();
        break;
      case 'listening':
        _agentStatus = AgentStatus.listening;
        // Play accumulated audio when agent is done speaking
        _voiceService.playAccumulatedAudio();
        notifyListeners();
        break;
      case 'audio_end':
        // Audio stream complete
        _voiceService.playAccumulatedAudio();
        break;
      case 'transcript':
        _handleTranscript(message.data);
        break;
      case 'final_score':
        _handleFinalScore(message.data);
        break;
      case 'round_score':
        // Handle round score display if needed
        break;
    }
  }

  void _handleTextMessage(Map<String, dynamic> data) {
    final text = data['text'] as String? ?? '';
    final stateStr = data['state'] as String? ?? '';
    final shouldRequestResume = data['should_request_resume'] as bool? ?? false;
    final roundInfoData = data['round_info'] as Map<String, dynamic>?;
    final isComplete = data['is_complete'] as bool? ?? false;

    if (text.isNotEmpty) {
      _addMessage(text, false);
    }

    _currentState = InterviewState.fromString(stateStr);
    _showResumeUpload = shouldRequestResume;

    if (roundInfoData != null) {
      _roundInfo = RoundInfo.fromJson(roundInfoData);
    }

    if (isComplete) {
      _currentState = InterviewState.endInterview;
    }

    notifyListeners();
  }

  void _handleStateUpdate(Map<String, dynamic> data) {
    final status = data['status'] as String? ?? '';

    switch (status) {
      case 'processing_audio':
        _agentStatus = AgentStatus.processing;
        break;
      case 'interrupted':
        _agentStatus = AgentStatus.listening;
        if (data['message'] != null) {
          _addMessage(data['message'] as String, false);
        }
        break;
      case 'connected':
        _isConnected = true;
        break;
    }

    notifyListeners();
  }

  void _handleUploadRequest(Map<String, dynamic> data) {
    final type = data['type'] as String? ?? '';
    if (type == 'resume') {
      _showResumeUpload = true;
      notifyListeners();
    }
  }

  void _handleTranscript(Map<String, dynamic> data) {
    final text = data['text'] as String? ?? '';
    if (text.isNotEmpty) {
      // Update the last user message with transcript
      if (_messages.isNotEmpty && _messages.last.isUser) {
        final lastIndex = _messages.length - 1;
        _messages[lastIndex] = _messages[lastIndex].copyWith(text: text);
        notifyListeners();
      }
    }
  }

  void _handleFinalScore(Map<String, dynamic> data) {
    _finalScore = FinalScore.fromJson(data);
    _currentState = InterviewState.endInterview;
    notifyListeners();
  }

  void _addMessage(String text, bool isUser) {
    final message = ChatMessage(
      id: const Uuid().v4(),
      text: text,
      isUser: isUser,
    );
    _messages.add(message);
    notifyListeners();
  }

  /// Start the interview
  Future<void> startInterview() async {
    _agentStatus = AgentStatus.processing;
    notifyListeners();

    _wsService.startInterview();
  }

  /// Send text message
  Future<void> sendTextMessage(String text) async {
    if (text.trim().isEmpty) return;

    _addMessage(text, true);
    _agentStatus = AgentStatus.processing;
    notifyListeners();

    _wsService.sendText(text);
  }

  /// Start voice recording
  Future<void> startRecording() async {
    final started = await _voiceService.startRecording();
    if (started) {
      _agentStatus = AgentStatus.listening;
      _addMessage('...', true); // Placeholder
      notifyListeners();
    }
  }

  /// Stop voice recording and send
  Future<void> stopRecordingAndSend() async {
    final audioData = await _voiceService.stopRecording();

    if (audioData != null) {
      _agentStatus = AgentStatus.processing;
      notifyListeners();

      // Send audio via WebSocket
      _wsService.sendBytes(audioData);
      _wsService.sendAudio();
    } else {
      // Remove placeholder message
      if (_messages.isNotEmpty && _messages.last.isUser) {
        _messages.removeLast();
      }
      _agentStatus = AgentStatus.idle;
      notifyListeners();
    }
  }

  /// Cancel recording
  Future<void> cancelRecording() async {
    await _voiceService.cancelRecording();

    // Remove placeholder message
    if (_messages.isNotEmpty &&
        _messages.last.isUser &&
        _messages.last.text == '...') {
      _messages.removeLast();
    }

    _agentStatus = AgentStatus.idle;
    notifyListeners();
  }

  /// Interrupt agent speech
  Future<void> interruptAgent() async {
    if (_agentStatus == AgentStatus.speaking) {
      await _voiceService.interrupt();
      _wsService.sendInterrupt();
      _agentStatus = AgentStatus.listening;
      notifyListeners();
    }
  }

  /// Upload resume
  Future<void> uploadResume(Uint8List content, String filename) async {
    _agentStatus = AgentStatus.processing;
    _showResumeUpload = false;
    notifyListeners();

    _wsService.sendResume(content, filename);
  }

  /// Toggle input mode
  void toggleInputMode() {
    _inputMode =
        _inputMode == InputMode.voice ? InputMode.text : InputMode.voice;
    notifyListeners();
  }

  /// Skip current round
  Future<void> skipCurrentRound() async {
    if (_currentState != InterviewState.conductRound) {
      return; // Can only skip during a round
    }

    _agentStatus = AgentStatus.processing;
    notifyListeners();

    _wsService.skipRound();
  }

  /// Check if skip is available
  bool get canSkipRound {
    return _currentState == InterviewState.conductRound ||
        _currentState == InterviewState.roundSelection;
  }

  /// Set input mode
  void setInputMode(InputMode mode) {
    _inputMode = mode;
    notifyListeners();
  }

  /// Get round progress percentage
  double get roundProgress {
    if (_roundInfo == null) return 0;
    return _roundInfo!.currentRoundNumber / _roundInfo!.totalRounds;
  }

  /// Get question progress percentage
  double get questionProgress {
    if (_roundInfo == null) return 0;
    return _roundInfo!.questionNumber / _roundInfo!.totalQuestions;
  }

  @override
  void dispose() {
    _wsSubscription?.cancel();
    _audioSubscription?.cancel();
    _connectionSubscription?.cancel();
    _wsService.dispose();
    _voiceService.dispose();
    super.dispose();
  }
}
