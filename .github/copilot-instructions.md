

# Copilot Instructions for kerbal

-   The package `kerbal` is a Python Project located in the folder `kerbal-folder`.
-   You need to call the `Get Python Environment Information` tool on the `kerbal` path to get the Python executable details.
-   Substitute the Python executable you get from the `Get Python Environment Information` tool anywhere you see `<python>` in these instructions.
    -   Run command for `kerbal`: `<python> -m kerbal`
    -   Command to run tests for `kerbal`: `<python> -m pytest kerbal/tests`
-   To run an editable install for the package `kerbal`, use the `Install Python Package` tool with the `kerbal-folder` path and arguments `['-e', '.']`.
-   In the workspace `launch.json` file, configurations related to this package have the prefix `kerbal`.
-   The package `kerbal` has a defined `pyproject.toml` file that you should use and keep up to date.
