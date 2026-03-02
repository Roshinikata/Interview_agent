import 'dart:async';
import 'dart:typed_data';
import 'dart:io';

import 'package:audioplayers/audioplayers.dart';
import 'package:record/record.dart';
import 'package:path_provider/path_provider.dart';
import 'package:permission_handler/permission_handler.dart';

/// Service for handling voice input/output
class VoiceService {
  final AudioRecorder _recorder = AudioRecorder();
  final AudioPlayer _player = AudioPlayer();

  bool _isRecording = false;
  bool _isPlaying = false;
  String? _recordingPath;

  final List<Uint8List> _audioChunks = [];
  final StreamController<double> _amplitudeController =
      StreamController<double>.broadcast();
  final StreamController<bool> _recordingStateController =
      StreamController<bool>.broadcast();
  final StreamController<bool> _playingStateController =
      StreamController<bool>.broadcast();

  Stream<double> get amplitudeStream => _amplitudeController.stream;
  Stream<bool> get recordingStateStream => _recordingStateController.stream;
  Stream<bool> get playingStateStream => _playingStateController.stream;

  bool get isRecording => _isRecording;
  bool get isPlaying => _isPlaying;

  /// Initialize voice service
  Future<bool> initialize() async {
    try {
      // Request microphone permission
      final status = await Permission.microphone.request();
      if (!status.isGranted) {
        print('Microphone permission denied');
        return false;
      }

      // Set up player listeners
      _player.onPlayerComplete.listen((_) {
        _isPlaying = false;
        _playingStateController.add(false);
      });

      _player.onPlayerStateChanged.listen((state) {
        _isPlaying = state == PlayerState.playing;
        _playingStateController.add(_isPlaying);
      });

      return true;
    } catch (e) {
      print('Voice service initialization error: $e');
      return false;
    }
  }

  /// Start recording
  Future<bool> startRecording() async {
    try {
      if (_isRecording) return false;

      // Check permission
      if (!await _recorder.hasPermission()) {
        return false;
      }

      // Get temp directory for recording
      final directory = await getTemporaryDirectory();
      _recordingPath =
          '${directory.path}/recording_${DateTime.now().millisecondsSinceEpoch}.webm';

      // Start recording
      await _recorder.start(
        const RecordConfig(
          encoder: AudioEncoder.opus,
          bitRate: 128000,
          sampleRate: 16000,
          numChannels: 1,
        ),
        path: _recordingPath!,
      );

      _isRecording = true;
      _recordingStateController.add(true);

      // Start amplitude monitoring
      _startAmplitudeMonitoring();

      return true;
    } catch (e) {
      print('Start recording error: $e');
      return false;
    }
  }

  /// Stop recording and return audio data
  Future<Uint8List?> stopRecording() async {
    try {
      if (!_isRecording) return null;

      final path = await _recorder.stop();
      _isRecording = false;
      _recordingStateController.add(false);

      if (path != null) {
        final file = File(path);
        if (await file.exists()) {
          final bytes = await file.readAsBytes();
          // Clean up temp file
          await file.delete();
          return bytes;
        }
      }

      return null;
    } catch (e) {
      print('Stop recording error: $e');
      _isRecording = false;
      _recordingStateController.add(false);
      return null;
    }
  }

  /// Cancel recording without returning data
  Future<void> cancelRecording() async {
    try {
      if (!_isRecording) return;

      await _recorder.stop();
      _isRecording = false;
      _recordingStateController.add(false);

      // Clean up temp file
      if (_recordingPath != null) {
        final file = File(_recordingPath!);
        if (await file.exists()) {
          await file.delete();
        }
      }
    } catch (e) {
      print('Cancel recording error: $e');
      _isRecording = false;
      _recordingStateController.add(false);
    }
  }

  /// Play audio from bytes
  Future<void> playAudio(Uint8List audioData) async {
    try {
      // Stop any current playback
      await stopPlayback();

      // Save to temp file
      final directory = await getTemporaryDirectory();
      final tempPath =
          '${directory.path}/playback_${DateTime.now().millisecondsSinceEpoch}.mp3';
      final file = File(tempPath);
      await file.writeAsBytes(audioData);

      // Play audio
      await _player.play(DeviceFileSource(tempPath));
      _isPlaying = true;
      _playingStateController.add(true);
    } catch (e) {
      print('Play audio error: $e');
      _isPlaying = false;
      _playingStateController.add(false);
    }
  }

  /// Add audio chunk for streaming playback
  void addAudioChunk(Uint8List chunk) {
    _audioChunks.add(chunk);
  }

  /// Play accumulated audio chunks
  Future<void> playAccumulatedAudio() async {
    if (_audioChunks.isEmpty) return;

    // Combine all chunks
    final totalLength =
        _audioChunks.fold<int>(0, (sum, chunk) => sum + chunk.length);
    final combined = Uint8List(totalLength);
    var offset = 0;
    for (final chunk in _audioChunks) {
      combined.setAll(offset, chunk);
      offset += chunk.length;
    }

    _audioChunks.clear();

    await playAudio(combined);
  }

  /// Clear accumulated audio chunks
  void clearAudioChunks() {
    _audioChunks.clear();
  }

  /// Stop audio playback
  Future<void> stopPlayback() async {
    try {
      await _player.stop();
      _isPlaying = false;
      _playingStateController.add(false);
    } catch (e) {
      print('Stop playback error: $e');
    }
  }

  /// Interrupt current playback (for user interruption)
  Future<void> interrupt() async {
    await stopPlayback();
    clearAudioChunks();
  }

  void _startAmplitudeMonitoring() {
    Timer.periodic(const Duration(milliseconds: 100), (timer) async {
      if (!_isRecording) {
        timer.cancel();
        return;
      }

      try {
        final amplitude = await _recorder.getAmplitude();
        // Normalize amplitude to 0-1 range
        final normalized = ((amplitude.current + 60) / 60).clamp(0.0, 1.0);
        _amplitudeController.add(normalized);
      } catch (e) {
        // Ignore amplitude errors
      }
    });
  }

  /// Dispose resources
  void dispose() {
    _recorder.dispose();
    _player.dispose();
    _amplitudeController.close();
    _recordingStateController.close();
    _playingStateController.close();
    _audioChunks.clear();
  }
}
