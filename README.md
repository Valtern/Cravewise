# CraveWise

CraveWise is a Flutter mobile foundation for finding meal ideas from what is in your pantry, your budget, and your food restrictions. This first version demonstrates the app's look, navigation, and state flow with local data. It does not calculate recommendations or connect to a backend.

## Run

Install the [Flutter SDK](https://docs.flutter.dev/get-started/install), then from this directory:

```sh
flutter pub get
flutter run
```

The scaffold includes Android and iOS projects. Building for iOS requires a macOS host with Xcode. For project checks, run `flutter analyze` and `flutter test`.

## Current flow

Welcome → Home → Pantry → Your needs → Meals. The bottom navigation also moves between the four main screens. Pantry selections, budget, and restrictions are held in Riverpod memory for the current app session. The Home summary reflects those selections.

The Pantry screen searches a small local ingredient catalog. Meals come from a mock asynchronous source. **Meal ideas are examples only:** they are not filtered by pantry contents, budget, or restrictions, and their costs are illustrative. Craving matching is shown as a future feature.

## Code map

```text
lib/
  core/routing/            Named routes and page mapping
  modules/
    welcome/               Introduction
    dashboard/             Home summary
    pantry/                Ingredient model, provider, and UI
    constraints/           Budget and restriction state and UI
    recommendations/       Meal model, mock source, provider, and UI
  shared/
    layouts/               Main page shell and navigation
    theme/                 Palette and Material theme
    widgets/               Reused panels, headings, and background
```

Feature-specific code stays inside `lib/modules/<feature>`. Cross-feature reusable code belongs in `lib/shared`. Application infrastructure belongs in `lib/core`. Pages compose feature widgets and read their providers; mock meal data stays in the recommendation source rather than in a widget.

## Dependencies and next steps

Flutter provides the UI and named `Navigator` routes. `flutter_riverpod` owns feature state and supplies meal data. The current route table is intentionally small, and there is no code generation or additional navigation package.

Later, a FastAPI integration can replace the mock meal source with a network-backed provider and add Dio configuration under `lib/core/network/`. Pantry and constraints can gain persistence or API-backed state behind their existing providers. PostgreSQL, semantic matching, embeddings, and RAG explanations are outside this mobile baseline.
