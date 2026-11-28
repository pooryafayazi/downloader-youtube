### first rename this file to cookies.txt
### later install Get cookies.txt LOCALLY extensions for chrome://extensions
### and sign in youtube and export cookies and save as  cookies.txt

## Requirements:
- Python 3.10+
- FFmpeg installed and available in PATH
- Node.js installed and available in PATH

```bash
winget install Gyan.FFmpeg
winget install OpenJS.NodeJS
ffmpeg --version
node --version
```

```bash
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
python manage.py makemigrations
python manage.py migrate
python manage.py runserver
```


update yt-dlp version: ([default] update yt-dlp-ejs package)
```bash
python -m pip install -U "yt-dlp[default]"
```

check the version:
```bash
python -m yt_dlp --version
```

remove cache:
```bash
python -m yt_dlp --rm-cache-dir
```
