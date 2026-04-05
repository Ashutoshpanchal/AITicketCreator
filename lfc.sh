#!/bin/bash

# Script to run linting and formatting checks on files/folders
# Usage: ./lfc.sh [--staged|-s] [--all|-a] [--name-only|-n] [--targets|-t] [--help|-h] [path1] [path2] [path3] ...
# If no arguments provided, automatically processes unstaged .py, .ts, and .tsx files
# Use --staged or -s to process staged files instead
# Use --all or -a to process all tracked .py, .ts, and .tsx files
# Use --name-only or -n to only show file names with issues (suppresses detailed output)
# Use --targets or -t to show which files would be checked (without running checks)
# Use --help or -h to show this help message

show_help() {
    cat << EOF
lfc.sh - Lint, Format, and Check

DESCRIPTION:
    Runs linting, formatting, and type checking on Python (.py) and TypeScript (.ts, .tsx) files.
    Python packages: api/ (agents/ services/ providers/ graph/ routers/) models/ db/

    For Python files: isort, ruff format, ruff check, pyright
    For TypeScript files: prettier, eslint

USAGE:
    ./lfc.sh [OPTIONS] [path1] [path2] [path3] ...

OPTIONS:
    -h, --help          Show this help message and exit
    -t, --targets       Show which files would be checked (without running checks)
    -s, --staged        Check staged files instead of unstaged files
    -a, --all           Check all tracked .py, .ts, and .tsx files in the repository
    -n, --name-only     Only show file names with issues (suppress detailed output)

BEHAVIOR:
    - If no paths are provided, automatically determines files to check based on flags
    - Default (no flags): Checks unstaged modified and untracked files
    - With --staged: Checks staged files
    - With --all: Checks all tracked files in the repository
    - If paths are provided, checks only those specific files/directories

EXAMPLES:
    ./lfc.sh                           # Check unstaged files
    ./lfc.sh --staged                  # Check staged files
    ./lfc.sh --all                     # Check all tracked files
    ./lfc.sh --targets                 # Show which unstaged files would be checked
    ./lfc.sh --targets --all           # Show all tracked files
    ./lfc.sh src/module.py             # Check a specific file
    ./lfc.sh --name-only               # Show only file names with issues

EXIT CODES:
    0 - All checks passed
    1 - Issues found or error occurred
EOF
    exit 0
}

# Don't exit on error - we want to collect all issues
set +e

# Track if any issues were found
HAS_ISSUES=0
SHOWN_PATH=0
CHECK_STAGED=0
CHECK_ALL=0
NAME_ONLY=0
SHOW_TARGETS=0
FILES_WITH_ISSUES=()

# Parse flags
ARGS=()
for arg in "$@"; do
    case "$arg" in
        --help|-h)
            show_help
            ;;
        --targets|-t)
            SHOW_TARGETS=1
            ;;
        --staged|-s)
            CHECK_STAGED=1
            ;;
        --all|-a)
            CHECK_ALL=1
            ;;
        --name-only|-n)
            NAME_ONLY=1
            ;;
        -*)
            echo "Error: Unknown flag '$arg'"
            echo "Use --help or -h for usage information"
            exit 1
            ;;
        *)
            ARGS+=("$arg")
            ;;
    esac
done
set -- "${ARGS[@]}"

# If no arguments provided, get .py, .ts, and .tsx files from git
if [ $# -eq 0 ]; then
    # Get files based on flags
    if [ $CHECK_ALL -eq 1 ]; then
        # Get all tracked files
        files=$(git ls-files | grep -E '\.(py|ts|tsx)$' || true)
        if [ -z "$files" ]; then
            echo "No tracked .py, .ts, or .tsx files found."
            exit 0
        fi
    elif [ $CHECK_STAGED -eq 1 ]; then
        # Get staged files
        files=$(git diff --cached --name-only --diff-filter=d | grep -E '\.(py|ts|tsx)$' || true)
        if [ -z "$files" ]; then
            echo "No staged .py, .ts, or .tsx files found."
            exit 0
        fi
    else
        # Get unstaged files (default behavior) - includes both modified tracked files and untracked files
        modified_files=$(git diff --name-only --diff-filter=d | grep -E '\.(py|ts|tsx)$' || true)
        untracked_files=$(git ls-files --others --exclude-standard | grep -E '\.(py|ts|tsx)$' || true)
        files=$(echo -e "${modified_files}\n${untracked_files}" | grep -v '^$' | sort -u || true)
        if [ -z "$files" ]; then
            echo "No unstaged .py, .ts, or .tsx files found."
            exit 0
        fi
    fi
    
    # Show which files are being checked (on one line) - skip if name-only mode
    if [ $NAME_ONLY -eq 0 ] && [ $SHOW_TARGETS -eq 0 ]; then
        echo "Checking: $(echo "$files" | tr '\n' ' ')"
        echo ""
    fi

    # Convert newline-separated files to array
    set -- $(echo "$files" | tr '\n' ' ')
fi

# If targets mode, show the files and exit
if [ $SHOW_TARGETS -eq 1 ]; then
    if [ $# -eq 0 ]; then
        echo "No files to check."
    else
        echo "Target files:"
        for file in "$@"; do
            echo "  $file"
        done
    fi
    exit 0
fi

# Process each provided path
for path in "$@"; do
    if [ ! -e "$path" ]; then
        echo "Error: Path '$path' does not exist"
        exit 1
    fi
    
    SHOWN_PATH=0
    
    # Check file extension to determine which tools to run
    if [[ "$path" == *.py ]]; then
        # Python file - run from repo root; api/ (agents/ services/ providers/ graph/) models/ db/ are the Python packages
        PY_PATH="$path"

        # Run isort and capture output (only show if there's an error)
        ISORT_OUTPUT=$(uv run isort "$PY_PATH" 2>&1)
        ISORT_EXIT=$?
        if [ $ISORT_EXIT -ne 0 ]; then
            # Track file with issues
            [[ ! " ${FILES_WITH_ISSUES[@]} " =~ " ${path} " ]] && FILES_WITH_ISSUES+=("$path")
            if [ $NAME_ONLY -eq 0 ]; then
                [ $SHOWN_PATH -eq 0 ] && echo "$path" && SHOWN_PATH=1
                echo "  isort:"
                echo "$ISORT_OUTPUT" | sed 's/^/    /'
            fi
            HAS_ISSUES=1
        fi
        
        # Run ruff format and capture output (only show if there's an error)
        RUFF_FORMAT_OUTPUT=$(uv run ruff format "$PY_PATH" 2>&1)
        RUFF_FORMAT_EXIT=$?
        if [ $RUFF_FORMAT_EXIT -ne 0 ]; then
            # Track file with issues
            [[ ! " ${FILES_WITH_ISSUES[@]} " =~ " ${path} " ]] && FILES_WITH_ISSUES+=("$path")
            if [ $NAME_ONLY -eq 0 ]; then
                [ $SHOWN_PATH -eq 0 ] && echo "$path" && SHOWN_PATH=1
                echo "  ruff format:"
                echo "$RUFF_FORMAT_OUTPUT" | sed 's/^/    /'
            fi
            HAS_ISSUES=1
        fi
        
        # Run ruff check and capture output (show if there are unfixable issues)
        RUFF_CHECK_OUTPUT=$(uv run ruff check "$PY_PATH" --fix 2>&1)
        RUFF_CHECK_EXIT=$?
        # Filter out "All checks passed!" success message and check if there's actual content
        RUFF_CHECK_FILTERED=$(echo "$RUFF_CHECK_OUTPUT" | grep -v "All checks passed!" | sed '/^[[:space:]]*$/d' || true)
        if [ $RUFF_CHECK_EXIT -ne 0 ] || [ -n "$RUFF_CHECK_FILTERED" ]; then
            # Track file with issues
            [[ ! " ${FILES_WITH_ISSUES[@]} " =~ " ${path} " ]] && FILES_WITH_ISSUES+=("$path")
            if [ $NAME_ONLY -eq 0 ]; then
                [ $SHOWN_PATH -eq 0 ] && echo "$path" && SHOWN_PATH=1
                echo "  ruff check:"
                echo "$RUFF_CHECK_FILTERED" | sed 's/^/    /'
            fi
            [ $RUFF_CHECK_EXIT -ne 0 ] && HAS_ISSUES=1
        fi
        
        # Run pyright and capture output
        PYRIGHT_OUTPUT=$(uv run pyright "$PY_PATH" 2>&1)
        PYRIGHT_EXIT=$?
        # pyright outputs info even on success, so only show if there are errors/warnings
        # Check if output contains errors or warnings (not just "0 errors, 0 warnings")
        if [ $PYRIGHT_EXIT -ne 0 ] || echo "$PYRIGHT_OUTPUT" | grep -qE "[1-9][0-9]* error" || echo "$PYRIGHT_OUTPUT" | grep -qE "[1-9][0-9]* warning"; then
            # Track file with issues
            [[ ! " ${FILES_WITH_ISSUES[@]} " =~ " ${path} " ]] && FILES_WITH_ISSUES+=("$path")
            if [ $NAME_ONLY -eq 0 ]; then
                [ $SHOWN_PATH -eq 0 ] && echo "$path" && SHOWN_PATH=1
                echo "  pyright:"
                echo "$PYRIGHT_OUTPUT" | sed 's/^/    /'
            fi
            [ $PYRIGHT_EXIT -ne 0 ] && HAS_ISSUES=1
        fi
    
    elif [[ "$path" == *.ts ]] || [[ "$path" == *.tsx ]]; then
        # TypeScript file - run prettier and eslint only if supervision_app/ exists
        if [[ ! -d supervision_app ]]; then
            if [ $NAME_ONLY -eq 0 ]; then
                echo "$path"
                echo "  (skipped: no supervision_app/ directory)"
            fi
        else
        # Run from supervision_app directory (where tools are configured)
        # Handle path: if it starts with supervision_app/, use relative path from there
        # Otherwise, prepend ../ to get to the file from supervision_app
        if [[ "$path" == supervision_app/* ]]; then
            TS_PATH="${path#supervision_app/}"
        elif [[ "$path" == /* ]]; then
            # Absolute path - try to make it relative, fallback to absolute
            TS_PATH="$path"
        else
            # Relative path from repo root - prepend ../
            TS_PATH="../$path"
        fi

        # Run prettier on this file only (npm run format uses a glob and would format all ts/tsx)
        PRETTIER_OUTPUT=$(cd supervision_app && npx prettier --write "$TS_PATH" 2>&1)
        PRETTIER_EXIT=$?
        if [ $PRETTIER_EXIT -ne 0 ]; then
            # Track file with issues
            [[ ! " ${FILES_WITH_ISSUES[@]} " =~ " ${path} " ]] && FILES_WITH_ISSUES+=("$path")
            if [ $NAME_ONLY -eq 0 ]; then
                [ $SHOWN_PATH -eq 0 ] && echo "$path" && SHOWN_PATH=1
                echo "  prettier:"
                echo "$PRETTIER_OUTPUT" | sed 's/^/    /'
            fi
            HAS_ISSUES=1
        fi
        
        # Run eslint (npm run lint)
        ESLINT_OUTPUT=$(cd supervision_app && npm run lint "$TS_PATH" 2>&1)
        ESLINT_EXIT=$?
        # Filter out npm command output and check for actual linting issues
        # Look for lines with file paths (containing slashes), line numbers, or problem counts
        ESLINT_FILTERED=$(echo "$ESLINT_OUTPUT" | grep -vE "^(>|npm)" | grep -E "(/[^/]+\.(ts|tsx)|[0-9]+:[0-9]+|✖|problems|error|warning)" || true)
        if [ $ESLINT_EXIT -ne 0 ] || [ -n "$ESLINT_FILTERED" ]; then
            # Track file with issues
            [[ ! " ${FILES_WITH_ISSUES[@]} " =~ " ${path} " ]] && FILES_WITH_ISSUES+=("$path")
            if [ $NAME_ONLY -eq 0 ]; then
                [ $SHOWN_PATH -eq 0 ] && echo "$path" && SHOWN_PATH=1
                echo "  eslint:"
                # Show the full output but filter out npm noise
                echo "$ESLINT_OUTPUT" | grep -vE "^(>|npm)" | sed '/^[[:space:]]*$/d' | sed 's/^/    /'
            fi
            # Mark as having issues if exit code is non-zero OR if there are actual problems reported
            if [ $ESLINT_EXIT -ne 0 ] || echo "$ESLINT_OUTPUT" | grep -qE "(✖|problems)"; then
                HAS_ISSUES=1
            fi
        fi
        fi
    fi
done

if [ $HAS_ISSUES -eq 0 ]; then
    echo "✓ All checks passed"
    exit 0
else
    if [ $NAME_ONLY -eq 0 ]; then
        echo ""
    fi
    echo "Issues found with ${FILES_WITH_ISSUES[*]}"
    exit 1
fi