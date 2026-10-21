import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../models/pantry_ingredient.dart';

/// Manual adaptation guidance; never changes the selected pantry or recipe cost.
class IngredientAdviceCard extends StatelessWidget {
  const IngredientAdviceCard({super.key, required this.advice});

  final IngredientAdvice advice;

  @override
  Widget build(BuildContext context) {
    final source = Uri.tryParse(advice.sourceUrl);
    final trustedSource =
        source != null &&
        source.scheme == 'https' &&
        source.host == 'www.canada.ca' &&
        source.userInfo.isEmpty &&
        (!source.hasPort || source.port == 443);
    final alternative = PantryIngredient(
      id: 0,
      name: advice.alternative,
    ).displayName;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            'Possible alternative: $alternative',
            style: Theme.of(context).textTheme.titleSmall,
          ),
          Text(advice.context),
          const SizedBox(height: 6),
          Text(advice.guidance),
          const SizedBox(height: 6),
          Text(advice.limitations),
          if (trustedSource)
            TextButton.icon(
              onPressed: () async {
                try {
                  final opened = await launchUrl(
                    source,
                    mode: LaunchMode.externalApplication,
                  );
                  if (!opened && context.mounted) {
                    ScaffoldMessenger.of(context).showSnackBar(
                      const SnackBar(
                        content: Text('Could not open the guidance source.'),
                      ),
                    );
                  }
                } catch (_) {
                  if (context.mounted) {
                    ScaffoldMessenger.of(context).showSnackBar(
                      const SnackBar(
                        content: Text('Could not open the guidance source.'),
                      ),
                    );
                  }
                }
              },
              icon: const Icon(Icons.open_in_new, size: 16),
              label: const Text("Canada's Food Guide"),
            ),
        ],
      ),
    );
  }
}
