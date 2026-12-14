import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import 'config.dart';

/// Something the server refused, with an Arabic message ready to show.
class ApiError implements Exception {
  ApiError(this.message, {this.status, this.code, this.fields = const {}});

  final String message;
  final int? status;
  final String? code;

  /// Field → messages, for forms.
  final Map<String, List<String>> fields;

  String? field(String name) => fields[name]?.first;

  @override
  String toString() => message;
}

/// One page of a DRF list.
class ApiPage<T> {
  ApiPage(this.items, this.count, this.hasMore);

  final List<T> items;
  final int count;
  final bool hasMore;
}

/// A thin JSON client for the Teryaq Jobs API with the bearer token.
class Api {
  Api({String? base, http.Client? client}) : base = base ?? apiBaseUrl(), _http = client ?? http.Client();

  final String base;
  final http.Client _http;
  String? token;

  /// Called when the server says the session is over (401).
  void Function()? onUnauthorized;

  Map<String, String> get _headers => {
    'Accept': 'application/json',
    'Content-Type': 'application/json',
    if (token != null) 'Authorization': 'Bearer $token',
  };

  Uri _uri(String path, [Map<String, dynamic>? query]) {
    final q = <String, String>{};
    query?.forEach((k, v) {
      if (v != null && '$v'.isNotEmpty) q[k] = '$v';
    });
    return Uri.parse('$base/$path').replace(queryParameters: q.isEmpty ? null : q);
  }

  Future<dynamic> get(String path, [Map<String, dynamic>? query]) => _send(() => _http.get(_uri(path, query), headers: _headers));

  Future<dynamic> post(String path, [Object? body]) =>
      _send(() => _http.post(_uri(path), headers: _headers, body: jsonEncode(body ?? {})));

  Future<dynamic> patch(String path, Object body) =>
      _send(() => _http.patch(_uri(path), headers: _headers, body: jsonEncode(body)));

  Future<dynamic> delete(String path) => _send(() => _http.delete(_uri(path), headers: _headers));

  /// PATCH with a file (profile photo, company logo).
  Future<dynamic> patchFile(String path, String field, List<int> bytes, String filename) {
    return _send(() async {
      final req = http.MultipartRequest('PATCH', _uri(path))
        ..headers.addAll({'Accept': 'application/json', if (token != null) 'Authorization': 'Bearer $token'})
        ..files.add(http.MultipartFile.fromBytes(field, bytes, filename: filename));
      return http.Response.fromStream(await _http.send(req));
    });
  }

  /// A paginated list: `?page=N`.
  Future<ApiPage<Map<String, dynamic>>> page(String path, {int page = 1, Map<String, dynamic>? query}) async {
    final data = await get(path, {...?query, 'page': page});
    final items = (data['results'] as List).cast<Map<String, dynamic>>();
    return ApiPage(items, data['count'] as int, data['next'] != null);
  }

  Future<dynamic> _send(Future<http.Response> Function() call) async {
    http.Response r;
    try {
      r = await call().timeout(const Duration(seconds: 20));
    } on TimeoutException {
      throw ApiError('السيرفر ما رد. تأكد من الإنترنت وجرّب كمان مرة.');
    } catch (_) {
      throw ApiError('ما في اتصال بالسيرفر. تأكد من الإنترنت.');
    }
    final text = utf8.decode(r.bodyBytes);
    final dynamic body = text.isEmpty ? null : _tryJson(text);
    if (r.statusCode >= 200 && r.statusCode < 300) return body;
    if (r.statusCode == 401) onUnauthorized?.call();
    throw _error(r.statusCode, body);
  }

  static dynamic _tryJson(String s) {
    try {
      return jsonDecode(s);
    } catch (_) {
      return null;
    }
  }

  static ApiError _error(int status, dynamic body) {
    final fields = <String, List<String>>{};
    String? message;
    String? code;
    if (body is Map) {
      code = body['code']?.toString();
      body.forEach((k, v) {
        if (k == 'detail') {
          message = v.toString();
        } else if (v is List) {
          fields['$k'] = v.map((e) => '$e').toList();
        } else if (v is String && k != 'code') {
          fields['$k'] = [v];
        }
      });
      message ??= fields.values.isNotEmpty ? fields.values.first.first : null;
    }
    message ??= switch (status) {
      403 => 'ما عندك صلاحية لهالشي.',
      404 => 'مو موجود.',
      429 => 'محاولات كتير، استنى شوي.',
      >= 500 => 'صار خطأ بالسيرفر. جرّب بعد شوي.',
      _ => 'ما زبطت العملية.',
    };
    return ApiError(message!, status: status, code: code, fields: fields);
  }
}
