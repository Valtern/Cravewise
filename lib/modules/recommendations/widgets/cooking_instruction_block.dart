import 'package:flutter/material.dart';

import '../../../shared/theme/app_theme.dart';
import '../models/cooking_instructions.dart';

class CookingInstructionBlock extends StatelessWidget {
  const CookingInstructionBlock({super.key, required this.block});

  final InstructionBlock block;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context).textTheme;
    final text = Text(
      block.text,
      style: switch (block.kind) {
        InstructionKind.heading => theme.titleMedium,
        InstructionKind.note => theme.bodyLarge?.copyWith(
          fontWeight: FontWeight.w600,
        ),
        InstructionKind.source => theme.bodySmall,
        _ => theme.bodyLarge,
      },
    );
    return Padding(
      padding: EdgeInsets.only(
        bottom: 14,
        top: block.kind == InstructionKind.heading ? 8 : 0,
      ),
      child: switch (block.kind) {
        InstructionKind.step => Semantics(
          container: true,
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Semantics(
                label: 'Step ${block.number}',
                child: ExcludeSemantics(
                  child: Container(
                    constraints: const BoxConstraints(
                      minWidth: 28,
                      minHeight: 28,
                    ),
                    padding: const EdgeInsets.symmetric(
                      horizontal: 6,
                      vertical: 3,
                    ),
                    alignment: Alignment.center,
                    decoration: BoxDecoration(
                      color: AppPalette.paper,
                      border: Border.all(color: AppPalette.line),
                      borderRadius: BorderRadius.circular(6),
                    ),
                    child: Text('${block.number}', style: theme.labelLarge),
                  ),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(child: text),
            ],
          ),
        ),
        InstructionKind.bullet => Padding(
          padding: const EdgeInsets.only(left: 40),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text('•', style: TextStyle(color: AppPalette.olive)),
              const SizedBox(width: 8),
              Expanded(child: text),
            ],
          ),
        ),
        InstructionKind.heading => Semantics(header: true, child: text),
        _ => text,
      },
    );
  }
}
