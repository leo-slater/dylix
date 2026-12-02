# English localization maintenance

This branch tracks the public v1.1.4 tag, commit `38b95e3c7a6315b6fab30d4a265132bc5dc24c4a`. Upstream build 284 declares English and Simplified Chinese. Its native screens largely assign Chinese literals directly, its help reader opens a single JSON file, and its remote service serves a single HTML/JavaScript pair.

## Edit a translation

For a native control, wrap the displayed literal in `DXText` and edit both target-specific `Dylix.strings` files under `Resources/Localization`. The Chinese source is the lookup key and fallback. Translate format strings before formatting. Keep placeholders in order, including their length modifiers, escaped percent signs and any named substitution tokens. Preserve the meaning of confirmation buttons and permission explanations. Pin assertions to operation IDs when testing navigation.

Keep translations at display boundaries. Routing keys, security decisions, saved preferences, API fields, Git conflict markers, developer instructions sent to models, and text entered by users can use Chinese independently of the interface. Refer to the Share extension and widget catalogs when a string is displayed in another process. FLEX runs in a separate host app and uses its own lookup helper. The upstream build packages a prebuilt FLEX dylib and Debian archive with a hash manifest. Updating plug-in source alone does not rebuild those assets.

Help articles retain their upstream IDs and links. Translate the title, subtitle, and sections in the English JSON. The build copies the original Chinese articles directly. For the remote frontend, each span in RemoteWeb.json identifies a reviewed source phrase by its UTF-8 byte offset. Keep the endpoint paths, JavaScript expressions, HTML structure, and escaping intact. After an upstream web change, review the changed source, update spans and translations, and calculate the SHA-256 of the exact source bytes. The builder rejects stale hashes and mismatched spans.

The Git diff viewer uses `Resources/Localization/GitDiff.json`. Each entry records the original text, its expected number of occurrences, and its English translation. Review the map alongside both source files if upstream changes the viewer. The two language variants use the same editor and styling assets. Pass the comparison kind independently of the displayed note, and pass original patch contents through untouched.

Pass import success as a boolean. Keep original article IDs when looking up help. Look up service errors at the point where they reach a user interface. For messages with arguments, translate the format string before inserting filenames, server messages, or user data.

The remote browser looks up known service errors and confirmation summaries using `RemoteMessages.json` and the main English table. Add only reviewed, fixed service messages. Preserve details such as filenames and operation arguments. Test a rejected pairing in both languages.

## Incorporate an upstream release

Create a review branch from the English branch. Fetch the official tags and merge the selected tag into the review branch. Record the tag, commit, edition, version, and build in the review. Inspect changes in the app, extensions, remote assets, FLEX packages, optional resources, build scripts, and help. Localize new presentation sites and check Chinese fallbacks. Review prebuilt components whenever their manifest changes.

Run the English IPA for review workflow by pushing the review branch with an `english-` prefix or opening a pull request. It uses the upstream Python build entry point on macOS, checks the finished device package, and uploads a review artifact and checksum. Its token has read-only contents access. Publishing a GitHub Release requires a separate maintainer action. Before publishing, have a reviewer inspect the translation diff, both languages, the recorded checksum, and device results for editing/building, signing, Share, Live Activities, remote pairing, and account-backed features. Track any outstanding issues in the review. Branch protection and release approvals require configuration in the destination GitHub repository.

For local macOS build prerequisites, see [the upstream build instructions](BUILDING.md). From the repository root, run:

```sh
python3 scripts/fetch_toolchain.py
python3 tests/EnglishLocalization.py
python3 scripts/build.py
python3 scripts/validate_english_ipa.py --stage build/device/TheosMobileCompiler.app --output build/review
```

The browser regression test needs Python Playwright and Chromium. Install them in the test environment and run `python3 tests/EnglishRemoteBrowser.py`. It exercises the pairing request, navigation and access restrictions against local fixtures in both languages. The upstream signing and SDK-selection tests also run without a device.

Run `python3 tests/EnglishDiffBrowser.py` for both languages, all comparison kinds, and offline viewing of a patch containing Chinese source text.
