# Connecting your own Astra account

WheelLab starts with local processing. The optional AI feature reviews motion quality and summarizes speed variation. You can run the replay, measurement pipeline and statistical experiments offline without signing in.

## Option A · Codex

1. Install the official [Codex CLI](https://developers.openai.com/codex/cli/) for Windows. Install it separately from WheelLab. Run `where.exe codex.exe` and `codex login status` in a new terminal. The native executable must be discoverable by WheelLab. A shell alias alone will not work.
2. Run `codex login` and complete the official sign-in yourself, or choose **Connect AI → Sign in with Codex**. If the system browser does not open, use the terminal flow. Restart WheelLab after changing PATH.
3. Choose **Connect AI → Use Codex** to check the current CLI session. Access to the requested model depends on your account and workspace. An authenticated CLI does not guarantee Astra access.
4. Use a trusted local installation. Codex runs an ephemeral, read-only review in a temporary working directory. Your own Codex settings and connected tools may apply. Use the direct API option if you require a request with no configured Codex tools.

## Option B · OpenAI API

1. Follow the [API quickstart](https://developers.openai.com/api/docs/quickstart). Create a key for your own project, limit access and review usage limits. API billing is separate from your ChatGPT subscription.
2. Set the user environment variable `OPENAI_API_KEY` outside WheelLab. Avoid putting keys in source files, screenshots, issue reports, command history or shared shell profiles. Environment variables are available to local processes running as your user.
3. Restart WheelLab and choose **Connect AI → Use API key**. It checks for the variable locally. Access is verified only on a real request. The request uses the [Responses API](https://developers.openai.com/api/docs/models/gpt-6.3-astra), model `gpt-6.3-astra`, and `store=false`. Provider retention policies still apply.

## Request, inspect, disconnect

Start a permitted motion study. Wait for tracked movement, then press **Ask Astra** once. The request filters the current sample and up to five previous summaries to finite numeric motion fields such as speed, coverage, duration and tilt. The source URL, video frames, audio, player names and browser cookies are excluded. Normal model usage limits and costs apply. The response is saved locally under the current session as a review text file.

Choose **Connect AI → Disconnect** to stop future reviews. This changes the local mode in `ai-mode.txt`. It does not revoke your API key, sign out of Codex, cancel an already running request or remove previous local results. Use the provider's tools to revoke credentials.

An authentication or quota error leaves local measurements running. No account is supplied with the app. No silent alternative model is substituted. The Astra Early, Astra Live, blend and paired-comparison labels describe historical experiments. The public build does not send automatic outcome requests. Follow the [OpenAI usage policies](https://openai.com/policies/usage-policies/), including the restriction on real-money gambling.
