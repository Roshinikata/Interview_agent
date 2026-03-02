/// Data models for the VLSI Interview Platform

class InterviewSession {
  final String sessionId;
  final String candidateName;
  final InterviewState currentState;
  final List<String> roundsCompleted;
  final int currentRoundIndex;

  InterviewSession({
    required this.sessionId,
    this.candidateName = '',
    this.currentState = InterviewState.greeting,
    this.roundsCompleted = const [],
    this.currentRoundIndex = 0,
  });

  factory InterviewSession.fromJson(Map<String, dynamic> json) {
    return InterviewSession(
      sessionId: json['session_id'] ?? '',
      candidateName: json['candidate_name'] ?? '',
      currentState: InterviewState.fromString(json['state'] ?? 'greeting'),
      roundsCompleted: List<String>.from(json['rounds_completed'] ?? []),
      currentRoundIndex: json['current_round_index'] ?? 0,
    );
  }
}

enum InterviewState {
  greeting,
  askName,
  askResume,
  resumeValidation,
  roundSelection,
  conductRound,
  roundFeedback,
  nextRound,
  finalEvaluation,
  endInterview,
  interrupted;

  static InterviewState fromString(String value) {
    switch (value) {
      case 'greeting':
        return InterviewState.greeting;
      case 'ask_name':
        return InterviewState.askName;
      case 'ask_resume':
        return InterviewState.askResume;
      case 'resume_validation':
        return InterviewState.resumeValidation;
      case 'round_selection':
        return InterviewState.roundSelection;
      case 'conduct_round':
        return InterviewState.conductRound;
      case 'round_feedback':
        return InterviewState.roundFeedback;
      case 'next_round':
        return InterviewState.nextRound;
      case 'final_evaluation':
        return InterviewState.finalEvaluation;
      case 'end_interview':
        return InterviewState.endInterview;
      case 'interrupted':
        return InterviewState.interrupted;
      default:
        return InterviewState.greeting;
    }
  }
}

class InterviewResponse {
  final String text;
  final InterviewState state;
  final bool shouldRequestResume;
  final RoundInfo? roundInfo;
  final bool isComplete;

  InterviewResponse({
    required this.text,
    required this.state,
    this.shouldRequestResume = false,
    this.roundInfo,
    this.isComplete = false,
  });

  factory InterviewResponse.fromJson(Map<String, dynamic> json) {
    return InterviewResponse(
      text: json['text'] ?? '',
      state: InterviewState.fromString(json['state'] ?? 'greeting'),
      shouldRequestResume: json['should_request_resume'] ?? false,
      roundInfo: json['round_info'] != null
          ? RoundInfo.fromJson(json['round_info'])
          : null,
      isComplete: json['is_complete'] ?? false,
    );
  }
}

class RoundInfo {
  final String roundId;
  final String roundName;
  final int questionNumber;
  final int totalQuestions;
  final int totalRounds;
  final int currentRoundNumber;

  RoundInfo({
    required this.roundId,
    required this.roundName,
    required this.questionNumber,
    required this.totalQuestions,
    required this.totalRounds,
    required this.currentRoundNumber,
  });

  factory RoundInfo.fromJson(Map<String, dynamic> json) {
    return RoundInfo(
      roundId: json['round_id'] ?? '',
      roundName: json['round_name'] ?? '',
      questionNumber: json['question_number'] ?? 0,
      totalQuestions: json['total_questions'] ?? 0,
      totalRounds: json['total_rounds'] ?? 5,
      currentRoundNumber: json['current_round_number'] ?? 1,
    );
  }
}

class RoundScore {
  final String roundId;
  final String roundName;
  final double totalScore;
  final int questionsAsked;
  final List<String> strengths;
  final List<String> weaknesses;
  final bool skipped;

  RoundScore({
    required this.roundId,
    required this.roundName,
    required this.totalScore,
    required this.questionsAsked,
    this.strengths = const [],
    this.weaknesses = const [],
    this.skipped = false,
  });

  factory RoundScore.fromJson(Map<String, dynamic> json) {
    return RoundScore(
      roundId: json['round_id'] ?? '',
      roundName: json['round_name'] ?? '',
      totalScore: (json['total_score'] ?? 0).toDouble(),
      questionsAsked: json['questions_asked'] ?? 0,
      strengths: List<String>.from(json['strengths'] ?? []),
      weaknesses: List<String>.from(json['weaknesses'] ?? []),
      skipped: json['skipped'] ?? false,
    );
  }
}

class FinalScore {
  final double overallScore;
  final double weightedScore;
  final double communicationScore;
  final String recommendation;
  final String summary;
  final Map<String, RoundScore> roundBreakdown;
  final List<String> strengths;
  final List<String> weaknesses;

  FinalScore({
    required this.overallScore,
    required this.weightedScore,
    required this.communicationScore,
    required this.recommendation,
    required this.summary,
    required this.roundBreakdown,
    this.strengths = const [],
    this.weaknesses = const [],
  });

  factory FinalScore.fromJson(Map<String, dynamic> json) {
    final finalData = json['final'] ?? {};
    final roundBreakdown = <String, RoundScore>{};

    json.forEach((key, value) {
      if (key != 'final' && value is Map<String, dynamic>) {
        roundBreakdown[key] = RoundScore.fromJson(value);
      }
    });

    return FinalScore(
      overallScore: (finalData['overall_score'] ?? 0).toDouble(),
      weightedScore: (finalData['weighted_score'] ?? 0).toDouble(),
      communicationScore: 0,
      recommendation: finalData['recommendation'] ?? '',
      summary: finalData['summary'] ?? '',
      roundBreakdown: roundBreakdown,
      strengths: [],
      weaknesses: [],
    );
  }
}

class ChatMessage {
  final String id;
  final String text;
  final bool isUser;
  final DateTime timestamp;
  final MessageStatus status;

  ChatMessage({
    required this.id,
    required this.text,
    required this.isUser,
    DateTime? timestamp,
    this.status = MessageStatus.sent,
  }) : timestamp = timestamp ?? DateTime.now();

  ChatMessage copyWith({
    String? text,
    MessageStatus? status,
  }) {
    return ChatMessage(
      id: id,
      text: text ?? this.text,
      isUser: isUser,
      timestamp: timestamp,
      status: status ?? this.status,
    );
  }
}

enum MessageStatus {
  sending,
  sent,
  error,
}

enum InputMode {
  voice,
  text,
}

enum AgentStatus {
  idle,
  listening,
  processing,
  speaking,
}

class WebSocketMessage {
  final String type;
  final dynamic data;

  WebSocketMessage({
    required this.type,
    required this.data,
  });

  factory WebSocketMessage.fromJson(Map<String, dynamic> json) {
    return WebSocketMessage(
      type: json['type'] ?? '',
      data: json['data'],
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'type': type,
      'data': data,
    };
  }
}
