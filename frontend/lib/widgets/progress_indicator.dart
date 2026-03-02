import 'package:flutter/material.dart';

import '../models/interview_models.dart';

class InterviewProgressIndicator extends StatelessWidget {
  final RoundInfo roundInfo;

  const InterviewProgressIndicator({
    super.key,
    required this.roundInfo,
  });

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Text(
              roundInfo.roundName,
              style: const TextStyle(
                color: Colors.white,
                fontSize: 16,
                fontWeight: FontWeight.bold,
              ),
            ),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
              decoration: BoxDecoration(
                color: const Color(0xFF6C63FF).withOpacity(0.2),
                borderRadius: BorderRadius.circular(12),
              ),
              child: Text(
                'Round ${roundInfo.currentRoundNumber}/${roundInfo.totalRounds}',
                style: const TextStyle(
                  color: Color(0xFF6C63FF),
                  fontSize: 12,
                  fontWeight: FontWeight.w500,
                ),
              ),
            ),
          ],
        ),
        const SizedBox(height: 12),
        Row(
          children: [
            Expanded(
              child: _buildProgressBar(
                label: 'Rounds',
                current: roundInfo.currentRoundNumber,
                total: roundInfo.totalRounds,
                color: const Color(0xFF6C63FF),
              ),
            ),
            const SizedBox(width: 16),
            Expanded(
              child: _buildProgressBar(
                label: 'Questions',
                current: roundInfo.questionNumber,
                total: roundInfo.totalQuestions,
                color: Colors.cyan,
              ),
            ),
          ],
        ),
        const SizedBox(height: 12),
        _buildRoundDots(),
      ],
    );
  }

  Widget _buildProgressBar({
    required String label,
    required int current,
    required int total,
    required Color color,
  }) {
    final progress = total > 0 ? current / total : 0.0;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Text(
              label,
              style: TextStyle(
                color: Colors.white.withOpacity(0.6),
                fontSize: 11,
              ),
            ),
            Text(
              '$current/$total',
              style: TextStyle(
                color: Colors.white.withOpacity(0.6),
                fontSize: 11,
              ),
            ),
          ],
        ),
        const SizedBox(height: 4),
        Container(
          height: 6,
          decoration: BoxDecoration(
            color: color.withOpacity(0.2),
            borderRadius: BorderRadius.circular(3),
          ),
          child: FractionallySizedBox(
            alignment: Alignment.centerLeft,
            widthFactor: progress.clamp(0.0, 1.0),
            child: Container(
              decoration: BoxDecoration(
                color: color,
                borderRadius: BorderRadius.circular(3),
              ),
            ),
          ),
        ),
      ],
    );
  }

  Widget _buildRoundDots() {
    final rounds = [
      'Aptitude',
      'Core',
      'Domain',
      'Tools',
      'Coding',
    ];

    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: List.generate(rounds.length, (index) {
        final isActive = index + 1 == roundInfo.currentRoundNumber;
        final isCompleted = index + 1 < roundInfo.currentRoundNumber;

        return Expanded(
          child: Row(
            children: [
              if (index > 0)
                Expanded(
                  child: Container(
                    height: 2,
                    color: isCompleted || isActive
                        ? const Color(0xFF6C63FF)
                        : Colors.white12,
                  ),
                ),
              Container(
                width: 24,
                height: 24,
                decoration: BoxDecoration(
                  color: isCompleted
                      ? const Color(0xFF6C63FF)
                      : isActive
                          ? const Color(0xFF6C63FF).withOpacity(0.3)
                          : Colors.white12,
                  shape: BoxShape.circle,
                  border: isActive
                      ? Border.all(
                          color: const Color(0xFF6C63FF),
                          width: 2,
                        )
                      : null,
                ),
                child: Center(
                  child: isCompleted
                      ? const Icon(
                          Icons.check,
                          color: Colors.white,
                          size: 14,
                        )
                      : Text(
                          '${index + 1}',
                          style: TextStyle(
                            color: isActive ? Colors.white : Colors.white54,
                            fontSize: 10,
                            fontWeight: FontWeight.bold,
                          ),
                        ),
                ),
              ),
              if (index < rounds.length - 1)
                Expanded(
                  child: Container(
                    height: 2,
                    color: isCompleted
                        ? const Color(0xFF6C63FF)
                        : Colors.white12,
                  ),
                ),
            ],
          ),
        );
      }),
    );
  }
}
