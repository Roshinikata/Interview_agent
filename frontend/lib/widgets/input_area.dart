import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_animate/flutter_animate.dart';

import '../models/interview_models.dart';

class InputArea extends StatefulWidget {
  final InputMode inputMode;
  final AgentStatus agentStatus;
  final Function(String) onTextSubmit;
  final VoidCallback onModeToggle;
  final VoidCallback onStartRecording;
  final VoidCallback onStopRecording;
  final VoidCallback onCancelRecording;
  final VoidCallback onInterrupt;

  const InputArea({
    super.key,
    required this.inputMode,
    required this.agentStatus,
    required this.onTextSubmit,
    required this.onModeToggle,
    required this.onStartRecording,
    required this.onStopRecording,
    required this.onCancelRecording,
    required this.onInterrupt,
  });

  @override
  State<InputArea> createState() => _InputAreaState();
}

class _InputAreaState extends State<InputArea> with TickerProviderStateMixin {
  final TextEditingController _textController = TextEditingController();
  final FocusNode _focusNode = FocusNode();
  bool _isRecording = false;
  Timer? _recordingTimer;
  int _recordingDuration = 0;

  @override
  void dispose() {
    _textController.dispose();
    _focusNode.dispose();
    _recordingTimer?.cancel();
    super.dispose();
  }

  void _startRecording() {
    setState(() {
      _isRecording = true;
      _recordingDuration = 0;
    });

    _recordingTimer = Timer.periodic(const Duration(seconds: 1), (timer) {
      setState(() {
        _recordingDuration++;
      });
    });

    widget.onStartRecording();
  }

  void _stopRecording() {
    _recordingTimer?.cancel();
    setState(() {
      _isRecording = false;
      _recordingDuration = 0;
    });

    widget.onStopRecording();
  }

  void _cancelRecording() {
    _recordingTimer?.cancel();
    setState(() {
      _isRecording = false;
      _recordingDuration = 0;
    });

    widget.onCancelRecording();
  }

  void _submitText() {
    final text = _textController.text.trim();
    if (text.isNotEmpty) {
      widget.onTextSubmit(text);
      _textController.clear();
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_isRecording) {
      return _buildRecordingUI();
    }

    if (widget.agentStatus == AgentStatus.speaking) {
      return _buildInterruptButton();
    }

    return widget.inputMode == InputMode.voice
        ? _buildVoiceInput()
        : _buildTextInput();
  }

  Widget _buildVoiceInput() {
    final isDisabled = widget.agentStatus == AgentStatus.processing;

    return Row(
      children: [
        _buildModeToggle(),
        const SizedBox(width: 12),
        Expanded(
          child: GestureDetector(
            onTap: isDisabled ? null : _startRecording,
            child: Container(
              padding: const EdgeInsets.symmetric(vertical: 16),
              decoration: BoxDecoration(
                color: isDisabled
                    ? const Color(0xFF2A3050).withOpacity(0.5)
                    : const Color(0xFF6C63FF),
                borderRadius: BorderRadius.circular(28),
              ),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  Icon(
                    Icons.mic,
                    color: isDisabled ? Colors.white38 : Colors.white,
                  ),
                  const SizedBox(width: 8),
                  Text(
                    isDisabled ? 'Processing...' : 'Tap to speak',
                    style: TextStyle(
                      color: isDisabled ? Colors.white38 : Colors.white,
                      fontWeight: FontWeight.w500,
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ],
    );
  }

  Widget _buildTextInput() {
    final isDisabled = widget.agentStatus == AgentStatus.processing;

    return Row(
      children: [
        _buildModeToggle(),
        const SizedBox(width: 12),
        Expanded(
          child: Container(
            decoration: BoxDecoration(
              color: const Color(0xFF2A3050),
              borderRadius: BorderRadius.circular(24),
            ),
            child: Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _textController,
                    focusNode: _focusNode,
                    enabled: !isDisabled,
                    style: const TextStyle(
                      color: Colors.white,
                      fontSize: 15,
                    ),
                    decoration: InputDecoration(
                      hintText: 'Type your response...',
                      hintStyle: TextStyle(
                        color: Colors.white.withOpacity(0.4),
                      ),
                      border: InputBorder.none,
                      contentPadding: const EdgeInsets.symmetric(
                        horizontal: 16,
                        vertical: 12,
                      ),
                    ),
                    onSubmitted: (_) => _submitText(),
                  ),
                ),
                IconButton(
                  onPressed: isDisabled ? null : _submitText,
                  icon: Icon(
                    Icons.send,
                    color: isDisabled
                        ? const Color(0xFF6C63FF).withOpacity(0.5)
                        : const Color(0xFF6C63FF),
                  ),
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }

  Widget _buildRecordingUI() {
    return Row(
      children: [
        IconButton(
          onPressed: _cancelRecording,
          icon: const Icon(
            Icons.close,
            color: Colors.red,
          ),
        ),
        const SizedBox(width: 8),
        Expanded(
          child: Container(
            padding: const EdgeInsets.symmetric(vertical: 16),
            decoration: BoxDecoration(
              color: const Color(0xFF2A3050),
              borderRadius: BorderRadius.circular(28),
            ),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                _buildPulsingDot(),
                const SizedBox(width: 12),
                Text(
                  _formatDuration(_recordingDuration),
                  style: const TextStyle(
                    color: Colors.white,
                    fontWeight: FontWeight.w500,
                    fontSize: 16,
                  ),
                ),
                const SizedBox(width: 12),
                const Text(
                  'Recording...',
                  style: TextStyle(
                    color: Colors.white70,
                  ),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(width: 8),
        IconButton(
          onPressed: _stopRecording,
          style: IconButton.styleFrom(
            backgroundColor: const Color(0xFF6C63FF),
            padding: const EdgeInsets.all(12),
          ),
          icon: const Icon(
            Icons.check,
            color: Colors.white,
          ),
        ),
      ],
    ).animate().fadeIn(duration: 200.ms);
  }

  Widget _buildInterruptButton() {
    return GestureDetector(
      onTap: widget.onInterrupt,
      child: Container(
        width: double.infinity,
        padding: const EdgeInsets.symmetric(vertical: 16),
        decoration: BoxDecoration(
          color: Colors.orange.withOpacity(0.2),
          borderRadius: BorderRadius.circular(28),
          border: Border.all(
            color: Colors.orange.withOpacity(0.5),
            width: 1,
          ),
        ),
        child: const Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(
              Icons.pan_tool,
              color: Colors.orange,
              size: 20,
            ),
            SizedBox(width: 8),
            Text(
              'Tap to interrupt',
              style: TextStyle(
                color: Colors.orange,
                fontWeight: FontWeight.w500,
              ),
            ),
          ],
        ),
      ),
    ).animate(onPlay: (controller) => controller.repeat()).shimmer(
          duration: 2000.ms,
          color: Colors.orange.withOpacity(0.3),
        );
  }

  Widget _buildModeToggle() {
    return Container(
      decoration: BoxDecoration(
        color: const Color(0xFF2A3050),
        borderRadius: BorderRadius.circular(12),
      ),
      child: Row(
        children: [
          _buildToggleButton(
            icon: Icons.mic,
            isSelected: widget.inputMode == InputMode.voice,
            onTap: () {
              if (widget.inputMode != InputMode.voice) {
                widget.onModeToggle();
              }
            },
          ),
          _buildToggleButton(
            icon: Icons.keyboard,
            isSelected: widget.inputMode == InputMode.text,
            onTap: () {
              if (widget.inputMode != InputMode.text) {
                widget.onModeToggle();
              }
            },
          ),
        ],
      ),
    );
  }

  Widget _buildToggleButton({
    required IconData icon,
    required bool isSelected,
    required VoidCallback onTap,
  }) {
    return GestureDetector(
      onTap: onTap,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 200),
        padding: const EdgeInsets.all(10),
        decoration: BoxDecoration(
          color: isSelected ? const Color(0xFF6C63FF) : Colors.transparent,
          borderRadius: BorderRadius.circular(10),
        ),
        child: Icon(
          icon,
          color: isSelected ? Colors.white : Colors.white54,
          size: 20,
        ),
      ),
    );
  }

  Widget _buildPulsingDot() {
    return TweenAnimationBuilder<double>(
      tween: Tween(begin: 0.8, end: 1.2),
      duration: const Duration(milliseconds: 500),
      curve: Curves.easeInOut,
      builder: (context, scale, child) {
        return Transform.scale(
          scale: scale,
          child: Container(
            width: 12,
            height: 12,
            decoration: const BoxDecoration(
              color: Colors.red,
              shape: BoxShape.circle,
            ),
          ),
        );
      },
    );
  }

  String _formatDuration(int seconds) {
    final minutes = (seconds ~/ 60).toString().padLeft(2, '0');
    final secs = (seconds % 60).toString().padLeft(2, '0');
    return '$minutes:$secs';
  }
}
