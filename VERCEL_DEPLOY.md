# Deploy on Vercel (no secret key or variables needed)

1. Push the CONTENTS of this folder to GitHub so manage.py and vercel.json are at the repo root.
2. Vercel > Add New > Project > import the repo. Root Directory: ./  Preset: Django or Other. Deploy.
3. No environment variables are required. The site starts with a temporary database (data resets).

For permanent data: create a free Neon database and add its postgresql:// link as DATABASE_URL, then redeploy.
Uploaded product photos need external storage (Cloudinary / Vercel Blob) - Vercel disk is not permanent.

Local run:   python manage.py runserver   then open  http://127.0.0.1:8000  (use http, not https)
