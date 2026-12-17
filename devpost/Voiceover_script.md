# Voiceover script (~2 min 55 s at a calm pace; the video has on-screen captions, so this is optional)

**[0:00] Title** Cold outreach is the most repetitive step in an early startup. This is the Founder Outreach Agent: it does the legwork, and a human approves every single send. It runs on free, open-weight models.

**[0:07] Problem** By hand, a lead takes about fifteen minutes: research, find the email, write something that isn't generic. With the agent it's about two minutes of review. Those are estimates you can replace with your own timings.

**[0:15] Overview** This is the dashboard. It shows what needs your decision today and an estimate of hours saved. A warm-up cap protects your sender reputation.

**[0:23] One click** One click and the agent scrapes each lead, classifies the buying signal, finds a contact, scores it and drafts. You can see the pipeline in the terminal. Nothing is sent.

**[0:40] Review** Best leads first. This draft is flagged: the model invented a four-million-dollar funding claim. The guard caught that claim, plus a link that isn't in the evidence. The evidence tab shows exactly what the AI read: no funding round anywhere. So I fix the hook myself. Approve stays locked until I confirm I checked the flags. My edit is saved and becomes a tone example next time.

**[1:10] Clean draft** A clean draft gets a score with a plain-language reason. I schedule it for nine tomorrow. If I'm not convinced, I reject with a reason, and that feeds the analytics.

**[1:30] Replies** The inbox agent classifies replies and drafts an answer, but I still approve it. Unsubscribes are the only automatic action: they go straight to a suppression list.

**[1:42] Plan and learn** Tomorrow turns the pipeline into a prioritised to-do list. Approved emails wait for their send time and the daily cap. Analytics show reply rate by signal and why I reject. The daily report goes to Slack, Discord or my phone.

**[2:00] Connect** Connect n8n with a webhook URL. The agent sends events when a draft is approved, sent, or a lead replies interested, so your workflow can log it to a CRM or book a call. Every delivery is logged, and n8n can never approve or send.

**[2:20] Under the hood** Nothing is sent unless a person approved that exact text. It costs about four hundred and forty tokens per lead, because the model writes only a short hook; scoring, the guard, follow-ups and analytics are plain code. There's even a zero-token rules mode. It's safe by default: test mode, warm-up caps, de-duplication, suppression and an opt-out line. Twenty-three tests pass.

**[2:35] Close** Plug in Ollama or a free Groq, Gemini or OpenRouter key and press go. You decide. The agent does the legwork. (Demo data is synthetic.)
