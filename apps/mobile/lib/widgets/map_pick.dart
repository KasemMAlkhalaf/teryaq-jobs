import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:geolocator/geolocator.dart';
import 'package:latlong2/latlong.dart';

import '../core/theme.dart';
import 'common.dart';

const damascus = LatLng(33.5138, 36.2765);

bool insideSyria(LatLng p) => p.latitude >= 32 && p.latitude <= 37.5 && p.longitude >= 35.5 && p.longitude <= 42.5;

/// The phone's position, or null (no permission, off, or outside Syria).
Future<LatLng?> currentPosition() async {
  try {
    if (!await Geolocator.isLocationServiceEnabled()) return null;
    var perm = await Geolocator.checkPermission();
    if (perm == LocationPermission.denied) perm = await Geolocator.requestPermission();
    if (perm == LocationPermission.denied || perm == LocationPermission.deniedForever) return null;
    final p = await Geolocator.getCurrentPosition(locationSettings: const LocationSettings(accuracy: LocationAccuracy.medium))
        .timeout(const Duration(seconds: 12));
    final ll = LatLng(p.latitude, p.longitude);
    return insideSyria(ll) ? ll : null;
  } catch (_) {
    return null;
  }
}

TileLayer osmTiles() => TileLayer(
  urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
  userAgentPackageName: 'org.teryaq.teryaq_jobs',
);

/// Full-screen map: move the map under the pin, then confirm.
class MapPickScreen extends StatefulWidget {
  const MapPickScreen({super.key, this.initial, this.title = 'حدّد الموقع'});

  final LatLng? initial;
  final String title;

  @override
  State<MapPickScreen> createState() => _MapPickScreenState();
}

class _MapPickScreenState extends State<MapPickScreen> {
  final _map = MapController();
  late LatLng _center = widget.initial ?? damascus;
  bool _locating = false;

  Future<void> _me() async {
    setState(() => _locating = true);
    final p = await currentPosition();
    if (!mounted) return;
    setState(() => _locating = false);
    if (p == null) {
      toast(context, 'ما قدرنا نعرف موقعك. حرّك الخريطة بإيدك.');
      return;
    }
    _map.move(p, 16);
    setState(() => _center = p);
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text(widget.title)),
    body: Stack(
      children: [
        FlutterMap(
          mapController: _map,
          options: MapOptions(
            initialCenter: _center,
            initialZoom: widget.initial == null ? 12 : 15,
            onPositionChanged: (camera, _) => _center = camera.center,
          ),
          children: [osmTiles(), const RichAttributionWidget(attributions: [TextSourceAttribution('OpenStreetMap')])],
        ),
        const IgnorePointer(
          child: Center(
            child: Padding(
              padding: EdgeInsets.only(bottom: 40),
              child: Icon(Icons.location_on_rounded, size: 48, color: BrandColors.danger),
            ),
          ),
        ),
        PositionedDirectional(
          end: 16,
          top: 16,
          child: FloatingActionButton.small(
            heroTag: 'me',
            onPressed: _locating ? null : _me,
            child: _locating ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2)) : const Icon(Icons.my_location_rounded),
          ),
        ),
        Positioned(
          left: 16,
          right: 16,
          bottom: 24,
          child: SafeArea(
            child: FilledButton.icon(
              icon: const Icon(Icons.check_rounded),
              label: const Text('اعتمد هالموقع'),
              onPressed: () {
                if (!insideSyria(_center)) {
                  toast(context, 'الموقع لازم يكون جوّا سوريا.');
                  return;
                }
                Navigator.pop(context, _center);
              },
            ),
          ),
        ),
      ],
    ),
  );
}
