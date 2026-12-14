import 'package:flutter/material.dart';

import '../../core/format.dart';
import '../../core/theme.dart';
import '../../widgets/common.dart';
import 'jobs_screens.dart';

class CompanyLogo extends StatelessWidget {
  const CompanyLogo({super.key, required this.company, this.size = 46});

  final Map<String, dynamic> company;
  final double size;

  @override
  Widget build(BuildContext context) {
    final logo = company['logo'] as String?;
    return Container(
      width: size,
      height: size,
      clipBehavior: Clip.antiAlias,
      decoration: BoxDecoration(color: BrandColors.jobsBg, borderRadius: BorderRadius.circular(size * .28)),
      child: logo != null
          ? Image.network(logo, fit: BoxFit.cover)
          : Icon(Icons.apartment_rounded, color: BrandColors.jobs, size: size * .52),
    );
  }
}

class JobCard extends StatelessWidget {
  const JobCard({super.key, required this.job, this.onChanged, this.trailing});

  final Map<String, dynamic> job;
  final VoidCallback? onChanged;
  final Widget? trailing;

  @override
  Widget build(BuildContext context) {
    final company = job['company'] as Map<String, dynamic>;
    final city = job['city'] as Map<String, dynamic>?;
    final mine = job['my_application'] as Map<String, dynamic>?;
    return Panel(
      onTap: () async {
        await Navigator.push(context, MaterialPageRoute(builder: (_) => JobDetailScreen(id: job['id'] as int)));
        onChanged?.call();
      },
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              CompanyLogo(company: company),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('${job['title']}', style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 15.5)),
                    Row(children: [
                      Flexible(child: Text('${company['name']}', overflow: TextOverflow.ellipsis, style: const TextStyle(color: BrandColors.textMuted))),
                      if (company['is_verified'] == true) ...[
                        const SizedBox(width: 4),
                        const Icon(Icons.verified_rounded, size: 16, color: BrandColors.freelance),
                      ],
                    ]),
                  ],
                ),
              ),
              if (trailing != null) trailing! else if (job['is_saved'] == true) const Icon(Icons.bookmark_rounded, color: BrandColors.jobs),
            ],
          ),
          const SizedBox(height: 10),
          Wrap(spacing: 6, runSpacing: 6, children: [
            Pill('${job['employment_type_label']}', color: BrandColors.jobs, background: BrandColors.jobsBg),
            Pill('${job['workplace_label']}'),
            if (city != null) Pill('${city['name']}', icon: Icons.place_rounded),
            if (job['status'] != 'open') statusPill('${job['status']}', '${job['status_label']}'),
            if (mine != null) statusPill('${mine['status']}', 'قدّمت · ${mine['status_label']}'),
          ]),
          const SizedBox(height: 8),
          Row(children: [
            Expanded(
              child: Text(salaryRange(job['salary_min'] as num?, job['salary_max'] as num?, '${job['currency']}'),
                  style: const TextStyle(fontWeight: FontWeight.w700, color: BrandColors.forest)),
            ),
            Text(ago(job['published_at'] ?? job['created_at']), style: const TextStyle(color: BrandColors.textMuted, fontSize: 12)),
          ]),
        ],
      ),
    );
  }
}
