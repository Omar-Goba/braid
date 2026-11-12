# TODO

- Convert blank or invalid asset path settings into `Err(StartupError)` at the parsing boundary.
- Convert invalid UTF-8 in asset files into an asset-load `Err(StartupError)`.
- Resolve default asset paths independently of the working directory when packaging the CLI.
