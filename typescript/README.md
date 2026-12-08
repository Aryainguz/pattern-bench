Runs ClickStack's own TypeScript Drain (upstream/main 0e99abaf9,
`packages/common-utils/src/drain`), configured like `minePatterns`.

    git -C <hyperdx repo> archive upstream/main packages/common-utils/src/drain | tar -x -C .
    # data/<System>.jsonl: one JSON array [EventId, Content] per line
    NODE_OPTIONS=--max-old-space-size=8192 <hyperdx repo>/node_modules/.bin/tsx bench.ts data/*.jsonl
