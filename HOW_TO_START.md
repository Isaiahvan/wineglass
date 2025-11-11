# How to Start the WineGlasses Server

## Quick Start (Windows)

### Option 1: Using the Batch File (Easiest)
1. **Double-click** `START_SERVER.bat` in the WineGlasses folder
2. The script will:
   - Create a virtual environment if it doesn't exist
   - Install dependencies if needed
   - Start the server automatically

### Option 2: Using PowerShell Script
1. **Right-click** `START_SERVER.ps1` and select "Run with PowerShell"
2. If you get an execution policy error, run this first:
   ```powershell
   Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
   ```

### Option 3: Manual Start
Follow the steps below.

## Manual Start Instructions

### Step 1: Open Terminal/Command Prompt
- Press `Win + R`, type `cmd` and press Enter, OR
- Open PowerShell from the Start menu

### Step 2: Navigate to the Project Folder
```bash
cd "C:\Personal Files\WineGlasses"
```

### Step 3: Activate Virtual Environment
```bash
# For Command Prompt (cmd)
.venv\Scripts\activate.bat

# For PowerShell
.venv\Scripts\Activate.ps1
```

If the virtual environment doesn't exist, create it first:
```bash
python -m venv .venv
```

### Step 4: Install Dependencies (if needed)
```bash
pip install -r requirements.txt
```

### Step 5: Start the Server
```bash
streamlit run app/main.py --server.port 8501
```

## Access the Application

Once the server starts, you'll see:
```
You can now view your Streamlit app in your browser.

Local URL: http://localhost:8501
Network URL: http://192.168.x.x:8501
```

**Open your browser** and go to: **http://localhost:8501**

## First Time Setup

1. **Register an Account:**
   - Click "Register" on the login page
   - Enter your organization name and email
   - Create a password
   - You'll be automatically logged in

2. **Configure OrderPort API (Optional):**
   - Go to Settings page
   - Enter your OrderPort Client ID
   - Enter your OrderPort API Key
   - Click "Save All Settings"

3. **Sync Data (Optional):**
   - Go to Settings page
   - Click "Sync All Data" to import your OrderPort data

## Troubleshooting

### "Python is not recognized"
- Make sure Python 3.8+ is installed
- Add Python to your PATH environment variable
- Or use the full path to Python: `C:\Python3x\python.exe`

### "Streamlit is not installed"
- Run: `pip install -r requirements.txt`
- Make sure you're in the virtual environment

### "Port 8501 is already in use"
- Stop any other Streamlit servers running
- Or use a different port: `streamlit run app/main.py --server.port 8502`

### "Database connection error"
- The app uses SQLite by default (no setup needed)
- If you see database errors, the database will be created automatically on first run

### "Module not found" errors
- Make sure you're in the virtual environment
- Run: `pip install -r requirements.txt`
- Restart the server

## Environment Variables (Optional)

The app works without a `.env` file, but you can create one for custom configuration:

Create a file named `.env` in the WineGlasses folder:
```env
# Database (SQLite for development)
DATABASE_URL=sqlite:///orderport.db

# For PostgreSQL (production):
# DATABASE_URL=postgresql://user:password@localhost:5432/wineglasses

# Security keys (auto-generated if not set)
JWT_SECRET_KEY=your-random-secret-key
ENCRYPTION_KEY=your-encryption-key

# Stripe (optional, for payments)
STRIPE_SECRET_KEY=sk_test_...
STRIPE_PUBLISHABLE_KEY=pk_test_...
```

## Stopping the Server

Press `Ctrl + C` in the terminal where the server is running.

## Next Steps

- Read `QUICK_START.md` for more detailed setup
- Read `README.md` for full documentation
- Read `STATUS.md` for implementation status



