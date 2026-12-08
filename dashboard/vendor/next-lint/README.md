# Next lint rules

Vendored from @next/eslint-plugin-next 16.3.8 under its original MIT terms in [LICENSE.txt](LICENSE.txt). [SOURCE.json](SOURCE.json) records every upstream file hash and the single modified helper. [UPSTREAM_PACKAGE.json](UPSTREAM_PACKAGE.json) is original package metadata, not an npm dependency declaration.

Only `dist/utils/get-root-dirs.js` is adapted: Node 24 built-in `fs.globSync` replaces fast-glob, with directory filtering, Windows path normalization, and a 1024-character/no-braces input limit. Use an array of paths rather than brace alternatives. The public workspace uses the default current directory. Symlink traversal is not supported. All 22 upstream rule implementations and their severities are preserved. Do not claim this is an upstream patch or silently replace the plugin during dependency upgrades.

When updating Next.js, review the matching upstream plugin, compare its rules and hashes, update this copy and its original license, and run lint-policy and scanner tests. Remove this adaptation when a compatible upstream dependency chain is available.
