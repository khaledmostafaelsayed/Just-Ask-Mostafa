<img src="assets/mustafa.png" width="76" alt="Just Ask Mustafa">

# Just Ask Mustafa · اسأل مصطفى

A bilingual Arabic/English portfolio project demonstrating a customer-support agent, Python tools, right-to-left Arabic UI, and repeatable evaluation checks. The default mode runs locally without an API key. Optional OpenAI Responses API function calling lets a model choose when to use the same local tools.

> **Demo safety:** `data/orders.json` and `data/faq.json` contain fictional sample information. Do not connect this demo to real customer data or use it to make real refunds.

Open [the standalone website](Website/index.html) from your downloaded copy, or run `python Preview.py` for a local browser preview. The sample store uses approved FAQ answers and an estimated return window. Use the Streamlit application for fictional order lookup and automated evaluation. [Arabic guide](START_HERE_AR.md).

## Features

- Streamlit chat interface with Arabic right-to-left support and an Arabic/English language selector.
- Brand name and taglines configurable in `config.json`.
- Three tools: order lookup, refund-window eligibility, and FAQ search.
- Optional OpenAI Responses API function calling.
- Six automated checks per language (Arabic and English) for order facts, tool use, missing IDs, unknown IDs, and refund-claim safety.
- Downloadable JSON evaluation report.
- Offline checks for order formats, ambiguous requests, invalid delivery ages and policy matching.

## Verify the demo before a walkthrough

Run these commands from the project root with Python 3.10 or newer. Both work without Streamlit, an API key or an internet connection.

```sh
python check_demo.py
python -m unittest discover -s tests -v
```

The first command prints a JSON summary for both languages. It returns exit code 1 if a suite is empty or a case fails. Only failed case names and counts are included. The second command runs the full unit suite. A passing demo does not certify a real store integration.

## Quick start — Windows + Visual Studio Code

1. Install Python 3.10 or newer from python.org if not already installed. In the VS Code terminal, verify:

   ```powershell
   python --version
   ```

2. Open this project folder in VS Code. Select **Terminal → New Terminal**.

3. Create and activate a virtual environment:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   If PowerShell blocks activation, use Command Prompt in VS Code and run:

   ```bat
   .venv\Scripts\activate.bat
   ```

4. Install packages:

   ```powershell
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
   ```

5. Launch the app:

   ```powershell
   python -m streamlit run app.py
   ```

6. In the browser, choose **العربية** or **English**. Try `فين الطلب ORD-1001؟` or `Where is order ORD-1001?`, then click the evaluation button.

## Optional: connect an OpenAI model

1. Create a local file named `.env` in the project root.
2. Put your API key after `OPENAI_API_KEY=` and optionally change `OPENAI_MODEL` to a model enabled for your account.
3. Restart Streamlit, then choose **OpenAI API** in the sidebar.

Keep `.env` private; it is included in `.gitignore`. API usage may incur charges. The local demo remains available without a key.

## Example prompts

Arabic:
- `فين الطلب ORD-1001؟`
- `هل أقدر أسترجع الطلب ORD-1002؟`
- `مدة الشحن كام؟`

English:
- `Where is order ORD-1001?`
- `Can I get a refund for ORD-1002?`
- `I want a refund for ORD-1003`
- `How long does shipping take?`
- `What payment methods do you accept?`
- `Where is my order?`

## Customise the name

Edit `config.json` to update `brand_name`, `brand_name_en`, the two taglines, and the icon (bundled image or emoji). The interface reads these settings at startup.

## Architecture

```text
app.py  (Streamlit UI)
  ├── agent.py  (local mode or OpenAI Responses API orchestration)
  ├── tools.py  (three controlled Python functions)
  ├── evaluator.py  (repeatable quality and safety assertions)
  ├── data/orders.json
  └── data/faq.json

 tests/test_project.py  (unit tests)
```

## Evaluation design

The evaluator checks expected facts, forbidden claims, and whether the appropriate tool was called. This is a lightweight deterministic baseline, not a complete measure of real-world AI quality. For production-grade evaluation, add more representative test cases, regression datasets, human review, security testing, latency/cost monitoring, and model-based evaluators.

## Two-line project summary for an application

**Built a bilingual Arabic/English customer-support agent in Python with order-lookup, refund-eligibility, and FAQ tools, plus an optional OpenAI tool-calling integration.**
**Designed Arabic and English automated regression checks for grounded answers, correct tool use, unknown-order handling, and preventing false claims that refunds were processed.**

## Optional voice controls

Use a recent Streamlit build with [Components v2](https://docs.streamlit.io/develop/api-reference/custom-components/st.components.v2.component).
For an older installation, run `python -m pip install --upgrade streamlit` in the project environment.
Older versions without v2 continue to support typed chat.

1. Start the app locally and select English or العربية. Choose the local demo and use fictional examples.
2. Tap the microphone icon. Grant microphone permission only if you want to dictate. Try “How long does shipping take?” or “مدة الشحن كام؟”.
3. Pause between phrases. Tap the microphone again to finish or wait for 15 seconds of inactivity. If the browser ends the session early, tap again to continue from the existing draft. Check the editable transcript, particularly IDs like `ORD-1001`, then choose **Send question**. Dictation alone never submits a question to the agent.
4. Tap the speaker icon to hear the latest assistant message. Tap again to stop it. The voice follows the original reply language.

The app uses browser speech features on demand. The [recognizer](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition) may send audio to a speech provider and require internet access.
[Synthesis voices](https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesis/getVoices) depend on your browser and device and may also use remote services.
Use typed chat with local mode for offline operation. No speech API key is required. This feature does not store audio in the application.
If recognition is unavailable, try localhost or HTTPS in a supported browser, check permission, or keep typing.

Run `node --test tests/voice.test.mjs tests/site.test.mjs` with Node.js 20+ to exercise the controls with simulated speech APIs.
The Python suite checks prompt handling with a simulated Streamlit component. For manual verification, test both languages, cancel and deny recording, review the draft, send once, clear chat, and check playback on a real device.
