# Annual-Planner
Python script to build a Yearly Planner

## Development Environment
- Create virtual environment: `python3 -m venv .venv`
- Activate it: `source .venv/bin/activate`
- Install dependencies: `pip install -r requirements.txt`
- Update dependencies list: `pip freeze > requirements.txt`
- **Font Setup**
  - Install DejaVu Sans on macOS: 
    ```bash
    brew tap homebrew/cask-fonts
    brew install --cask font-dejavu-sans
    ```
  - Locate the font file:
    ```bash
    mdls -name kMDItemPath -raw /Library/Fonts/DejaVu\ Sans.ttf
    ```
  - Update `DEJAVU_TTF` in `remarkable_planner_2026.py` if necessary.
