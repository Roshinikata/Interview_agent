import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'package:provider/provider.dart';

import '../models/interview_models.dart';
import '../services/interview_provider.dart';
import '../widgets/chat_bubble.dart';
import '../widgets/input_area.dart';
import '../widgets/progress_indicator.dart';
import '../widgets/resume_upload_widget.dart';
import '../widgets/speaking_indicator.dart';
import 'score_screen.dart';

class InterviewScreen extends StatefulWidget {
  const InterviewScreen({super.key});

  @override
  State<InterviewScreen> createState() => _InterviewScreenState();
}

class _InterviewScreenState extends State<InterviewScreen>
    with TickerProviderStateMixin {
  final ScrollController _scrollController = ScrollController();
  bool _isInitializing = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _initializeInterview();
  }

  Future<void> _initializeInterview() async {
    final provider = context.read<InterviewProvider>();

    final success = await provider.initialize();

    if (mounted) {
      setState(() {
        _isInitializing = false;
        if (!success) {
          _error = 'Failed to connect to interview server';
        }
      });

      if (success) {
        // Start the interview after a brief delay
        await Future.delayed(const Duration(milliseconds: 500));
        if (mounted) {
          provider.startInterview();
        }
      }
    }
  }

  void _scrollToBottom() {
    if (_scrollController.hasClients) {
      _scrollController.animateTo(
        _scrollController.position.maxScrollExtent,
        duration: const Duration(milliseconds: 300),
        curve: Curves.easeOut,
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFF0A0E21),
      body: SafeArea(
        child: _isInitializing
            ? _buildLoadingState()
            : _error != null
                ? _buildErrorState()
                : _buildInterviewContent(),
      ),
    );
  }

  Widget _buildLoadingState() {
    return Center(
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          const CircularProgressIndicator(
            color: Color(0xFF6C63FF),
          ),
          const SizedBox(height: 24),
          Text(
            'Setting up your interview...',
            style: TextStyle(
              color: Colors.white.withOpacity(0.8),
              fontSize: 16,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildErrorState() {
    return Center(
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Icon(
            Icons.error_outline,
            color: Colors.red.shade400,
            size: 64,
          ),
          const SizedBox(height: 16),
          Text(
            _error!,
            style: const TextStyle(
              color: Colors.white,
              fontSize: 16,
            ),
            textAlign: TextAlign.center,
          ),
          const SizedBox(height: 24),
          ElevatedButton(
            onPressed: () {
              setState(() {
                _isInitializing = true;
                _error = null;
              });
              _initializeInterview();
            },
            style: ElevatedButton.styleFrom(
              backgroundColor: const Color(0xFF6C63FF),
              padding: const EdgeInsets.symmetric(horizontal: 32, vertical: 16),
            ),
            child: const Text('Retry'),
          ),
        ],
      ),
    );
  }

  Widget _buildInterviewContent() {
    return Consumer<InterviewProvider>(
      builder: (context, provider, child) {
        // Navigate to score screen when interview is complete
        if (provider.currentState == InterviewState.endInterview &&
            provider.finalScore != null) {
          WidgetsBinding.instance.addPostFrameCallback((_) {
            Navigator.of(context).pushReplacement(
              MaterialPageRoute(
                builder: (_) => ScoreScreen(finalScore: provider.finalScore!),
              ),
            );
          });
        }

        // Scroll to bottom when messages change
        WidgetsBinding.instance.addPostFrameCallback((_) => _scrollToBottom());

        return Column(
          children: [
            _buildHeader(provider),
            if (provider.roundInfo != null) _buildProgressSection(provider),
            Expanded(
              child: _buildChatArea(provider),
            ),
            if (provider.showResumeUpload) _buildResumeUpload(provider),
            _buildBottomSection(provider),
          ],
        );
      },
    );
  }

  Widget _buildHeader(InterviewProvider provider) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: const Color(0xFF1A1F36),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withOpacity(0.2),
            blurRadius: 8,
            offset: const Offset(0, 2),
          ),
        ],
      ),
      child: Row(
        children: [
          Container(
            padding: const EdgeInsets.all(8),
            decoration: BoxDecoration(
              color: const Color(0xFF6C63FF).withOpacity(0.2),
              borderRadius: BorderRadius.circular(12),
            ),
            child: const Icon(
              Icons.memory,
              color: Color(0xFF6C63FF),
              size: 28,
            ),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'VLSI Technical Interview',
                  style: TextStyle(
                    color: Colors.white,
                    fontSize: 18,
                    fontWeight: FontWeight.bold,
                  ),
                ),
                Text(
                  _getStatusText(provider),
                  style: TextStyle(
                    color: Colors.white.withOpacity(0.6),
                    fontSize: 12,
                  ),
                ),
              ],
            ),
          ),
          _buildConnectionIndicator(provider),
        ],
      ),
    );
  }

  String _getStatusText(InterviewProvider provider) {
    switch (provider.agentStatus) {
      case AgentStatus.speaking:
        return 'Interviewer speaking...';
      case AgentStatus.listening:
        return 'Listening...';
      case AgentStatus.processing:
        return 'Processing...';
      case AgentStatus.idle:
      default:
        return 'Ready';
    }
  }

  Widget _buildConnectionIndicator(InterviewProvider provider) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
      decoration: BoxDecoration(
        color: provider.isConnected
            ? Colors.green.withOpacity(0.2)
            : Colors.red.withOpacity(0.2),
        borderRadius: BorderRadius.circular(20),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            width: 8,
            height: 8,
            decoration: BoxDecoration(
              color: provider.isConnected ? Colors.green : Colors.red,
              shape: BoxShape.circle,
            ),
          ),
          const SizedBox(width: 6),
          Text(
            provider.isConnected ? 'Connected' : 'Disconnected',
            style: TextStyle(
              color: provider.isConnected ? Colors.green : Colors.red,
              fontSize: 12,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildProgressSection(InterviewProvider provider) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      color: const Color(0xFF141829),
      child: Column(
        children: [
          InterviewProgressIndicator(
            roundInfo: provider.roundInfo!,
          ),
          if (provider.canSkipRound) ...[
            const SizedBox(height: 12),
            _buildSkipButton(provider),
          ],
        ],
      ),
    ).animate().fadeIn(duration: 300.ms);
  }

  Widget _buildSkipButton(InterviewProvider provider) {
    return GestureDetector(
      onTap: () => _showSkipConfirmation(context, provider),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
        decoration: BoxDecoration(
          color: Colors.orange.withOpacity(0.1),
          borderRadius: BorderRadius.circular(20),
          border: Border.all(
            color: Colors.orange.withOpacity(0.3),
            width: 1,
          ),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              Icons.skip_next,
              color: Colors.orange.shade300,
              size: 18,
            ),
            const SizedBox(width: 6),
            Text(
              'Skip This Round',
              style: TextStyle(
                color: Colors.orange.shade300,
                fontSize: 12,
                fontWeight: FontWeight.w500,
              ),
            ),
          ],
        ),
      ),
    );
  }

  void _showSkipConfirmation(BuildContext context, InterviewProvider provider) {
    showDialog(
      context: context,
      builder: (BuildContext context) {
        return AlertDialog(
          backgroundColor: const Color(0xFF1A1F36),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(16),
          ),
          title: const Row(
            children: [
              Icon(Icons.warning_amber, color: Colors.orange),
              SizedBox(width: 8),
              Text(
                'Skip Round?',
                style: TextStyle(color: Colors.white),
              ),
            ],
          ),
          content: Text(
            'Are you sure you want to skip "${provider.roundInfo?.roundName ?? 'this round'}"?\n\nYou will receive 0 points for this round.',
            style: TextStyle(
              color: Colors.white.withOpacity(0.8),
              height: 1.5,
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(context).pop(),
              child: Text(
                'Cancel',
                style: TextStyle(color: Colors.white.withOpacity(0.6)),
              ),
            ),
            ElevatedButton(
              onPressed: () {
                Navigator.of(context).pop();
                provider.skipCurrentRound();
              },
              style: ElevatedButton.styleFrom(
                backgroundColor: Colors.orange,
              ),
              child: const Text('Skip Round'),
            ),
          ],
        );
      },
    );
  }

  Widget _buildChatArea(InterviewProvider provider) {
    return Stack(
      children: [
        ListView.builder(
          controller: _scrollController,
          padding: const EdgeInsets.all(16),
          itemCount: provider.messages.length,
          itemBuilder: (context, index) {
            final message = provider.messages[index];
            return ChatBubble(
              message: message,
              showAvatar: index == 0 ||
                  provider.messages[index - 1].isUser != message.isUser,
            ).animate().fadeIn(duration: 200.ms).slideX(
                  begin: message.isUser ? 0.1 : -0.1,
                  duration: 200.ms,
                );
          },
        ),
        if (provider.agentStatus == AgentStatus.speaking)
          Positioned(
            bottom: 16,
            left: 0,
            right: 0,
            child: Center(
              child: GestureDetector(
                onTap: provider.interruptAgent,
                child: const SpeakingIndicator(),
              ),
            ),
          ),
      ],
    );
  }

  Widget _buildResumeUpload(InterviewProvider provider) {
    return ResumeUploadWidget(
      onUpload: (content, filename) {
        provider.uploadResume(content, filename);
      },
    ).animate().fadeIn(duration: 300.ms).slideY(begin: 0.2);
  }

  Widget _buildBottomSection(InterviewProvider provider) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: const Color(0xFF1A1F36),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withOpacity(0.2),
            blurRadius: 8,
            offset: const Offset(0, -2),
          ),
        ],
      ),
      child: InputArea(
        inputMode: provider.inputMode,
        agentStatus: provider.agentStatus,
        onTextSubmit: provider.sendTextMessage,
        onModeToggle: provider.toggleInputMode,
        onStartRecording: provider.startRecording,
        onStopRecording: provider.stopRecordingAndSend,
        onCancelRecording: provider.cancelRecording,
        onInterrupt: provider.interruptAgent,
      ),
    );
  }

  @override
  void dispose() {
    _scrollController.dispose();
    super.dispose();
  }
}
