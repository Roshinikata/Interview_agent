import 'dart:convert';
import 'dart:typed_data';

import 'package:http/http.dart' as http;
import 'package:http_parser/http_parser.dart';

import '../models/interview_models.dart';

/// API service for REST endpoints
class ApiService {
  static const String _baseUrl = 'http://localhost:8000/api';

  /// Create a new interview session
  Future<String?> createSession() async {
    try {
      final response = await http.post(
        Uri.parse('$_baseUrl/session/create'),
        headers: {'Content-Type': 'application/json'},
      );

      if (response.statusCode == 200) {
        final data = jsonDecode(response.body);
        return data['session_id'];
      }
    } catch (e) {
      print('Create session error: $e');
    }
    return null;
  }

  /// Get session information
  Future<InterviewSession?> getSession(String sessionId) async {
    try {
      final response = await http.get(
        Uri.parse('$_baseUrl/session/$sessionId'),
      );

      if (response.statusCode == 200) {
        final data = jsonDecode(response.body);
        return InterviewSession.fromJson(data);
      }
    } catch (e) {
      print('Get session error: $e');
    }
    return null;
  }

  /// Send text input
  Future<InterviewResponse?> sendText(String sessionId, String text) async {
    try {
      final response = await http.post(
        Uri.parse('$_baseUrl/session/$sessionId/text'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({
          'text': text,
          'session_id': sessionId,
        }),
      );

      if (response.statusCode == 200) {
        final data = jsonDecode(response.body);
        return InterviewResponse.fromJson(data);
      }
    } catch (e) {
      print('Send text error: $e');
    }
    return null;
  }

  /// Upload resume
  Future<InterviewResponse?> uploadResume(
    String sessionId,
    Uint8List content,
    String filename,
  ) async {
    try {
      final uri = Uri.parse('$_baseUrl/session/$sessionId/resume');
      final request = http.MultipartRequest('POST', uri);

      // Determine content type
      final contentType = filename.toLowerCase().endsWith('.pdf')
          ? MediaType('application', 'pdf')
          : MediaType('text', 'plain');

      request.files.add(http.MultipartFile.fromBytes(
        'file',
        content,
        filename: filename,
        contentType: contentType,
      ));

      final streamedResponse = await request.send();
      final response = await http.Response.fromStream(streamedResponse);

      if (response.statusCode == 200) {
        final data = jsonDecode(response.body);
        return InterviewResponse.fromJson(data);
      }
    } catch (e) {
      print('Upload resume error: $e');
    }
    return null;
  }

  /// Get final scores
  Future<FinalScore?> getScores(String sessionId) async {
    try {
      final response = await http.get(
        Uri.parse('$_baseUrl/session/$sessionId/scores'),
      );

      if (response.statusCode == 200) {
        final data = jsonDecode(response.body);
        return FinalScore.fromJson(data['round_scores']);
      }
    } catch (e) {
      print('Get scores error: $e');
    }
    return null;
  }

  /// Start interview
  Future<InterviewResponse?> startInterview(String sessionId) async {
    try {
      final response = await http.post(
        Uri.parse('$_baseUrl/session/$sessionId/start'),
        headers: {'Content-Type': 'application/json'},
      );

      if (response.statusCode == 200) {
        final data = jsonDecode(response.body);
        return InterviewResponse.fromJson(data);
      }
    } catch (e) {
      print('Start interview error: $e');
    }
    return null;
  }

  /// Get configuration
  Future<Map<String, dynamic>?> getConfig() async {
    try {
      final response = await http.get(
        Uri.parse('$_baseUrl/config'),
      );

      if (response.statusCode == 200) {
        return jsonDecode(response.body);
      }
    } catch (e) {
      print('Get config error: $e');
    }
    return null;
  }

  /// Health check
  Future<bool> healthCheck() async {
    try {
      final response = await http.get(
        Uri.parse('http://localhost:8000/'),
      );
      return response.statusCode == 200;
    } catch (e) {
      return false;
    }
  }
}
