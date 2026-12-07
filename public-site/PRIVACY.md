# Local-library privacy

LearningGuitar has no accounts, analytics, upload API or cloud library service. Selecting a library file reads it with the browser File API. Scores are saved in IndexedDB on that device; practice settings are in localStorage. The public site’s Content Security Policy blocks fetch/WebSocket connections and external scripts. Imported libraries are JSON data, not executable scripts; remote image paths and links are discarded.

Opening the hosted app still makes normal requests for its public files to GitHub Pages. GitHub may keep normal hosting/access logs under its own policies. Those requests do not contain your imported score data. Source links open Mutopia only when you follow them.

Browser storage is not encrypted by this app and is not a private user account. Other people using the same browser profile can see the imported library. Other trusted applications on the same origin (for example another project on the same `USERNAME.github.io` host) share the browser’s storage boundary. Import only into an installation whose owner and code you trust.

Use Remove beside a library to delete it from this browser. You can also clear the website’s stored data in browser settings. Keep the original import file somewhere private: clearing data, changing domain, switching browsers/devices or using private browsing can make the saved library unavailable. Removing a library does not delete your file from disk.

Owning a book or importing its scores locally does not grant permission to redistribute that file. Keep private library files outside your public repository and website output.
