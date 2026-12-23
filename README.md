<img src="docs/banner.svg" width="100%" alt="DocuQuery. Ask your documents, see the exact page.">

# DocuQuery AI

**[Try the live demo](https://dipesh-docuquery.onrender.com/)** (the first load can take about a minute)

Upload several documents, ask a question, and get a streamed answer that cites the file and page it came from.

## How it works

1. **Split:** each PDF, TXT or MD file is split into overlapping chunks of up to 900 characters, labelled with file and page.
2. **Embed:** Gemini turns each chunk into a vector, stored in a FAISS index.
3. **Search:** the question is embedded too, and the five closest chunks are found by cosine similarity.
4. **Answer:** the model may only use those chunks, and cites them as [1], [2].
5. **Stream:** the answer arrives as JSON lines, each checked with Zod in the browser.

**Stack:** Python, FastAPI, LangChain, FAISS, Gemini, Next.js, TypeScript, Zod

## Run it

Get a key from [Google AI Studio](https://aistudio.google.com/apikey).

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
export GOOGLE_API_KEY=your-key                      # Windows PowerShell: $env:GOOGLE_API_KEY="your-key"
uvicorn app.main:app --reload
```

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. Run the backend tests with `python -m pytest` inside `backend`.

## Deploy

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/Dipeshpandey07/docuquery-ai)

The Docker image holds the website and the API, so it runs as one service. Render asks for your Gemini API key. Free services sleep when idle, so the first visit can take about a minute.

## Limits

- Documents are kept in memory and disappear when the server restarts.
- Scanned PDFs need OCR first.
- All visitors share a limit of 10 AI requests a minute and 200 a day. There is no login.
- Text you upload is sent to the Gemini API.
