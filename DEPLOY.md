# Deploying VisionAssist AI to a Public Website (Free)

You can deploy **VisionAssist AI** for free on **Streamlit Community Cloud** so anyone can open your submission link from a laptop or phone—no localhost or IDE required!

When deployed online, VisionAssist AI automatically switches to **Web / Browser Mode**:
- Uses the visitor's own webcam via **WebRTC** (with a **Snapshot Mode** fallback for restricted Wi-Fi networks).
- Speaks obstacle alerts through the visitor's own browser speakers via the **Web Speech API**.
- Runs the same **YOLO11n** detection, `LEFT | CENTRE | RIGHT` zone analysis, and visual proximity approximation.

When run locally on Windows (`streamlit run app.py`), it continues using native OpenCV webcam capture and offline `pyttsx3` voice automatically.

---

## Step 1 — Push Project to GitHub

1. Create a new public (or private) repository on [GitHub](https://github.com/new) named `visionassist-ai`.
2. In PowerShell inside `f:\visionassist`, run:

```powershell
git init
git add .
git commit -m "Initial commit: VisionAssist AI Phase 1 (Local + Cloud)"
git branch -M main
git remote add origin https://github.com/<YOUR_USERNAME>/visionassist-ai.git
git push -u origin main
```

*(Note: `.gitignore` automatically skips `.venv/`, cache files, and large `.pt` weights—Streamlit Cloud downloads `yolo11n.pt` automatically on first run.)*

---

## Step 2 — Deploy Free on Streamlit Community Cloud

1. Go to [share.streamlit.io](https://share.streamlit.io/) and sign in with GitHub.
2. Click **Create app** (or **New app**).
3. Select:
   - **Repository:** `<YOUR_USERNAME>/visionassist-ai`
   - **Branch:** `main`
   - **Main file path:** `app.py`
4. Open **Advanced settings** and choose **Python 3.12** (recommended for fastest installs on cloud servers).
5. Click **Deploy!**

Wait ~2–4 minutes for the first build to install dependencies and download `yolo11n.pt`.

---

## Step 3 — Share Your Submission Link

Once deployed, you will get a permanent public URL like:

```text
https://visionassist-ai.streamlit.app
```

Anyone opening that link can:
1. Choose **Live Stream (WebRTC)** and click **START** to stream their webcam live, or use **Snapshot Mode (Photo)**.
2. Allow camera permission in the browser.
3. See real-time bounding boxes, `LEFT | CENTRE | RIGHT` zones, visual proximity approximations, and hear spoken warnings.

---

## Testing Cloud Mode Locally (Optional)

Before pushing to GitHub, you can preview the exact browser Web Mode on your Windows laptop:

```powershell
$env:VISIONASSIST_MODE = "cloud"
streamlit run app.py
```

Reset back to native local Windows mode anytime with:

```powershell
Remove-Item Env:VISIONASSIST_MODE
streamlit run app.py
```
