/// Present source boundaries without rewriting sentences or cooking methods.
enum InstructionKind { step, bullet, heading, note, source, paragraph }

class InstructionBlock {
  const InstructionBlock(this.kind, this.text, {this.number});

  final InstructionKind kind;
  final String text;
  final int? number;
}

final _numbered = RegExp(
  '^(?:Step\\s+)?(\\d{1,3})(?:[.):]|(?=\\s+(?:$_actions|While|In\\s+(?:a|an|the)|Using|Meanwhile)\\b))\\s+(.+)\$',
  caseSensitive: false,
);
final _bullet = RegExp(r'^[-*•]\s+(.+)$');
final _heading = RegExp(
  r'^(?:#{1,6}\s+(.+?)(?:\s+#{1,6})?|={2,6}\s*(.*?)\s*={2,6})$',
);
const _plainHeadings = {
  'method',
  'instructions',
  'directions',
  'preparation',
  'notes',
  'warnings',
  'ingredients',
};
bool _isHeading(String text) =>
    _heading.hasMatch(text) ||
    _plainHeadings.contains(text.toLowerCase()) ||
    (text.length <= 80 && text.endsWith(':') && !text.contains('://'));
final _notice = RegExp(
  r'^(?:(?:Source warnings?|Warnings?|Caution|Notes?|Tips?|Timing|Category|Main recipe|Ingredients|Source|Credits?|Attribution)\s*:|Ingredient composition varies;|Copyright\s|©)',
  caseSensitive: false,
);
final _source = RegExp(
  r'^(?:Adapted from Wikibooks contributors:|Source:|License:|Source publication:|Changes:|Credits?:|Attribution:|Copyright\s|©)',
  caseSensitive: false,
);
const _actions =
    r'(?:Add|Arrange|Bake|Beat|Blend|Boil|Bring|Chill|Chop|Combine|Cook|Cool|Cover|Cut|Drain|Fold|Fry|Heat|Knead|Let|Mix|Peel|Place|Pour|Preheat|Reduce|Refrigerate|Remove|Rinse|Roast|Season|Serve|Simmer|Slice|Spread|Sprinkle|Stir|Transfer|Turn|Whisk)';

List<InstructionBlock> formatCookingInstructions(String instructions) {
  final lines = instructions
      .replaceAll('\r\n', '\n')
      .replaceAll('\r', '\n')
      .split('\n');
  final blocks = <InstructionBlock>[];
  final hasNumbers = lines.any((line) => _numbered.hasMatch(line.trim()));
  final firstMethod = lines
      .where(
        (line) =>
            line.trim().isNotEmpty &&
            !_source.hasMatch(line.trim()) &&
            !_notice.hasMatch(line.trim()) &&
            !_isHeading(line.trim()),
      )
      .firstOrNull;
  final baseIndent = firstMethod == null
      ? 0
      : firstMethod.length - firstMethod.trimLeft().length;
  var nextNumber = 1;
  var separated = true;
  var sourceFooter = false;
  var sectionIsNotes = false;
  var noticeContinuation = false;
  for (final line in lines) {
    final text = line.trim();
    if (text.isEmpty) {
      separated = true;
      continue;
    }
    final indented = line.length - line.trimLeft().length > baseIndent;
    if (_plainHeadings.contains(
      text.toLowerCase().replaceFirst(RegExp(r':$'), ''),
    )) {
      sourceFooter = false;
      noticeContinuation = false;
    }
    final numbered = _numbered.firstMatch(text);
    final bullet = _bullet.firstMatch(text);
    if (_source.hasMatch(text)) {
      sourceFooter = true;
      blocks.add(InstructionBlock(InstructionKind.source, text));
    } else if (_notice.hasMatch(text)) {
      blocks.add(InstructionBlock(InstructionKind.note, text));
      noticeContinuation = RegExp(
        r'^(?:Source warnings?|Warnings?|Caution|Notes?|Tips?|Timing)\s*:',
        caseSensitive: false,
      ).hasMatch(text);
      if (noticeContinuation) sourceFooter = false;
      // A bare Notes/Ingredients heading applies to its following lines.
      if (text.endsWith(':')) sectionIsNotes = true;
    } else if (bullet != null && noticeContinuation) {
      blocks.add(InstructionBlock(InstructionKind.note, bullet.group(1)!));
    } else if (sourceFooter) {
      blocks.add(InstructionBlock(InstructionKind.source, text));
    } else if (_isHeading(text)) {
      final heading = _heading.firstMatch(text);
      final title = heading?.group(1) ?? heading?.group(2) ?? text;
      blocks.add(InstructionBlock(InstructionKind.heading, title));
      sectionIsNotes = {
        'notes',
        'warnings',
        'ingredients',
      }.contains(title.toLowerCase().replaceFirst(RegExp(r':$'), ''));
    } else if (sectionIsNotes) {
      blocks.add(
        InstructionBlock(
          bullet == null ? InstructionKind.note : InstructionKind.bullet,
          bullet?.group(1) ?? text,
        ),
      );
    } else if (indented &&
        (bullet != null || numbered != null) &&
        blocks.isNotEmpty &&
        {
          InstructionKind.step,
          InstructionKind.bullet,
        }.contains(blocks.last.kind)) {
      blocks.add(
        InstructionBlock(InstructionKind.bullet, bullet?.group(1) ?? text),
      );
    } else if (numbered != null) {
      final number = int.parse(numbered.group(1)!);
      blocks.add(
        InstructionBlock(
          InstructionKind.step,
          numbered.group(2)!,
          number: number,
        ),
      );
      nextNumber = number + 1;
    } else if (!separated &&
        bullet == null &&
        blocks.isNotEmpty &&
        ((noticeContinuation && blocks.last.kind == InstructionKind.note) ||
            (hasNumbers &&
                {
                  InstructionKind.step,
                  InstructionKind.bullet,
                }.contains(blocks.last.kind)))) {
      final previous = blocks.removeLast();
      blocks.add(
        InstructionBlock(
          previous.kind,
          '${previous.text}\n$text',
          number: previous.number,
        ),
      );
    } else {
      blocks.add(
        InstructionBlock(
          InstructionKind.step,
          bullet?.group(1) ?? text,
          number: nextNumber++,
        ),
      );
    }
    separated = false;
  }
  // Split only an unmarked paragraph with clear imperative action boundaries.
  // Keep clauses, qualifications, abbreviations and decimals within their action.
  if (blocks.where((b) => b.kind == InstructionKind.step).length == 1 &&
      !hasNumbers &&
      !lines.any((line) => _bullet.hasMatch(line.trim()))) {
    final i = blocks.indexWhere((b) => b.kind == InstructionKind.step);
    final text = blocks[i].text;
    final boundaries = RegExp('(?<=[.!?])\\s+(?=$_actions\\b)');
    final parts = text.split(boundaries);
    if (parts.length > 1 && RegExp('^$_actions\\b').hasMatch(text)) {
      blocks.replaceRange(i, i + 1, [
        for (var n = 0; n < parts.length; n++)
          InstructionBlock(InstructionKind.step, parts[n], number: n + 1),
      ]);
    } else {
      blocks[i] = InstructionBlock(InstructionKind.paragraph, text);
    }
  }
  return List.unmodifiable(blocks);
}
