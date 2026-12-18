# Design-system foundation — migration plan

## Scope of this preparation branch
This branch establishes rules and a repeatable read-only inventory. It must not change screen appearance or behavior.

## Source layout discovered in the repository
The Android project is stored in `BulutKamera-1.5-dev-kaynak.zip` and extracted by `.github/workflows/build-apk.yml` into `source/bulutkamera-work`. The build applies a sequence of Python source patches after extraction. Therefore, the authoritative UI inventory must run against the extracted, fully patched Android source immediately before compilation—not only against the repository root.

## Required central resources (after inventory review)
- `app/src/main/res/values/colors.xml`: semantic color tokens.
- `app/src/main/res/values/dimens.xml`: dimensions, spacing, radii, icon sizes, and control heights.
- `app/src/main/res/values/styles.xml`: typography and reusable component styles.
- `app/src/main/res/values/themes.xml` (and `values-night` if present): app theme referencing the tokens.
- Kotlin theme accessors only where programmatic views cannot consume XML styles directly.

## Required component families
Screen background; primary/secondary/icon buttons; FAB; card/list row; toolbar; bottom navigation; filter chip; status pill; text input; dialog/menu; online/offline indicator.

## Migration order
1. Run the read-only audit against the final extracted source (all existing patch scripts included).
2. Review the generated inventory and record exact current values before moving them.
3. Add semantic tokens/styles that reproduce the current values exactly.
4. Replace literals with resource/style references in small, verifiable groups. Do not adjust values.
5. Add shared includes/custom views only where they do not alter hierarchy, IDs, dimensions, click listeners, or navigation.
6. Re-run the audit; remaining literals must be classified as non-UI, protocol/media constants, or unavoidable platform values. No UI literal may remain.
7. Run unit tests and assembleDebug; compare screenshots before/after to prove visual parity.

## Current status
The audit harness is installed. Central resource generation and screen binding are deliberately gated on its first report so that token values are grounded in the real extracted source rather than guessed from patch scripts. No screen source or visual value is changed in this preparation commit.
