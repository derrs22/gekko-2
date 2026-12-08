"use strict";
Object.defineProperty(exports, "__esModule", {
    value: true
});
Object.defineProperty(exports, "getRootDirs", {
    enumerable: true,
    get: function() {
        return getRootDirs;
    }
});
// Gekko 2 adaptation: see vendor/next-lint/README.md.
var _fs = require("node:fs");
var _path = require("node:path");
/**
 * Process a Next.js root directory glob.
 */ var processRootDir = function(rootDir) {
    if (rootDir.length > 1024 || /[{}]/.test(rootDir)) {
        throw new Error("Next lint rootDir must be at most 1024 characters and contain no braces; use an array for alternatives.");
    }
    return _fs.globSync(rootDir.replace(/\\/g, '/'), {withFileTypes: true})
        .filter(function(entry) { return entry.isDirectory(); })
        .map(function(entry) { return _path.join(entry.parentPath, entry.name); });
};
var getRootDirs = function(context) {
    var rootDirs = [
        context.cwd
    ];
    var nextSettings = context.settings.next || {};
    var rootDir = nextSettings.rootDir;
    if (typeof rootDir === 'string') {
        rootDirs = processRootDir(rootDir);
    } else if (Array.isArray(rootDir)) {
        rootDirs = rootDir.map(function(dir) {
            return typeof dir === 'string' ? processRootDir(dir) : [];
        }).flat();
    }
    return rootDirs;
};
