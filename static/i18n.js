/* Tamil / English switch for the customer panel.
   - Text in the page is translated by exact match (D) or pattern (P).
   - Blocks written in Tamil carry their English version in data-en.
   - New text added later by the page's own scripts is translated too (MutationObserver).
   The choice is remembered per device (localStorage + cookie). */
(function () {
  const D = {
    // navigation & header
    "Campaigns": "Campaigns", "Templates & Buttons": "Templates & Buttons", "Chats": "Chats", "Numbers": "Numbers",
    "Contacts": "Contacts", "AI Bot": "AI Bot", "Logout": "வெளியேறு", "Install": "Install",
    "📲 App-ஆ install பண்ணலாம்": "📲 App-ஆ install பண்ணலாம்",
    "Renew with a serial key →": "Serial key மூலம் renew பண்ணுங்க →", "⏰ Your plan ends in": "⏰ உங்க plan முடிய இன்னும்",
    "⏰ Your free demo ends in": "⏰ உங்க free demo முடிய இன்னும்", "← Super admin": "← Super admin",
    // dashboard
    "Messages sent": "அனுப்பிய messages", "Read": "படிச்சது", "Failed": "தோல்வி", "Opted out": "Opt-out ஆனவங்க",
    "AI bot": "AI bot", "none": "இல்லை", "anthropic": "Claude AI", "openai": "OpenAI",
    "📤 New bulk campaign (Excel upload)": "📤 புது bulk campaign (Excel upload)",
    "Campaign name": "Campaign பெயர்", "Send from number": "எந்த number-லிருந்து அனுப்பணும்",
    "Connect a number first": "முதல்ல ஒரு number-ஐ இணைங்க",
    "Template must be approved on this number's WhatsApp account.": "இந்த number-ஓட WhatsApp account-ல template approve ஆகியிருக்கணும்.",
    "Send to": "யாருக்கு அனுப்பணும்", "Excel / CSV file": "Excel / CSV file", "Saved contacts / group": "சேமிச்ச contacts / group",
    "All saved contacts": "எல்லா சேமிச்ச contacts", "Excel / CSV file *": "Excel / CSV file *",
    "Needs a column named": "இதுல ஒரு column பெயர் வேணும்:", "(or mobile/number). Optional": "(அல்லது mobile/number). விருப்பம்:",
    "Country code": "Country code", "Add automatically": "தானா சேர்க்கவும்",
    "9876543210 → +919876543210. Numbers that already have +91 / 91 are left as they are.": "9876543210 → +919876543210. ஏற்கனவே +91 / 91 இருக்கிற நம்பர்களை மாத்தாது.",
    "Approved template *": "Approve ஆன template *", "Create templates with buttons in": "Buttons-ஓட template உருவாக்க:",
    "Template language": "Template மொழி", "Variable columns (for {{1}}, {{2}}…)": "Variable columns ({{1}}, {{2}}…-க்கு)",
    "Comma-separated Excel column names, in order.": "Excel column பெயர்களை comma போட்டு, வரிசையா.",
    "More columns (header / link / coupon)": "மேலும் columns (header / link / coupon)", "Header variable column": "Header variable column",
    "Dynamic link column": "Dynamic link column", "Fills {{1}} at the end of a URL button.": "URL button கடைசியில் {{1}}-ஐ நிரப்பும்.",
    "Coupon code column": "Coupon code column", "For Copy-code button.": "Copy-code button-க்கு.",
    "When to send?": "எப்போ அனுப்பணும்?", "Send now": "இப்போவே அனுப்பு", "⏰ Schedule for later": "⏰ பின்னர் அனுப்ப schedule",
    "Date & time": "தேதி & நேரம்", "Indian time (Asia/Kolkata). App must be running at that time — then it sends automatically.": "இந்திய நேரம். அந்த நேரத்தில் app ஓடிக்கிட்டு இருக்கணும் — அப்போ தானா அனுப்பும்.",
    "🚀 Start sending": "🚀 அனுப்ப ஆரம்பி", "⏰ Schedule campaign": "⏰ Campaign schedule பண்ணு",
    "Name": "பெயர்", "Template": "Template", "Status": "நிலை", "Sent": "அனுப்பியது", "Total": "மொத்தம்", "From": "எதிலிருந்து",
    "Scheduled / Created": "Schedule / உருவாக்கியது", "No campaigns yet.": "இன்னும் campaign இல்லை.",
    "queued": "வரிசையில்", "sending": "அனுப்புது", "done": "முடிஞ்சது", "paused": "நிறுத்தியது", "cancelled": "ரத்து",
    "scheduled": "schedule ஆனது", "sent": "அனுப்பியது", "delivered": "சேர்ந்தது", "read": "படிச்சாங்க", "failed": "தோல்வி",
    // campaign page
    "Template:": "Template:", "⏸ Pause": "⏸ நிறுத்து", "▶ Resume": "▶ தொடர்", "↻ Retry failed": "↻ தோல்வியானதை மறுபடி அனுப்பு",
    "✕ Cancel": "✕ ரத்து", "🚀 Send now instead": "🚀 இப்போவே அனுப்பு", "Reschedule": "நேரம் மாற்று", "Tap again to cancel": "ரத்து செய்ய மறுபடி தொடுங்க",
    "📊 Button / poll results": "📊 Button / poll முடிவுகள்", "Phone": "Phone", "Variables": "Variables", "Button pressed": "அழுத்தின button",
    "Error": "பிழை", "Updated": "Update ஆனது", "— will send automatically.": "— தானா அனுப்பும்.", "⏰ Scheduled for": "⏰ Schedule:",
    // templates
    "🧩 New template with buttons": "🧩 Buttons-ஓட புது template", "Template name *": "Template பெயர் *",
    "small letters, numbers, _ only": "சின்ன எழுத்து, எண், _ மட்டும்", "Category": "வகை", "Language": "மொழி",
    "Header (optional)": "Header (விருப்பம்)", "Message body *": "Message *", "Footer (optional)": "Footer (விருப்பம்)",
    "Buttons": "Buttons", "(max 10 · 1 call · 2 links)": "(அதிகபட்சம் 10 · call 1 · link 2)",
    "✅ Yes / No poll": "✅ Yes / No poll", "📊 Poll (3 options)": "📊 Poll (3 options)", "📞 Call": "📞 Call",
    "💬 WhatsApp": "💬 WhatsApp", "🔗 Website": "🔗 Website", "↩️ Quick reply": "↩️ Quick reply", "🏷️ Copy code": "🏷️ Copy code",
    "Submit to Meta for approval": "Meta-க்கு approval-க்கு அனுப்பு", "Preview": "Preview",
    "Your templates": "உங்க templates", "↻ Sync status from Meta": "↻ Meta-லிருந்து status sync",
    "Auto-reply when a customer taps a button (empty = AI bot answers):": "Customer button தொட்டா auto-reply (காலியா விட்டா AI bot பதில் சொல்லும்):",
    "Save auto-replies": "Auto-replies save பண்ணு", "No templates yet. Create one above, or Sync to pull existing templates from Meta.": "இன்னும் template இல்லை. மேல உருவாக்குங்க, அல்லது Sync பண்ணி Meta-லிருந்து கொண்டு வாங்க.",
    "Button text": "Button text", "Call us": "Call பண்ணுங்க", "Chat with us": "எங்களோட chat", "Book online": "Online-ல book",
    "Phone number e.g. 9876543210": "Phone number உதா: 9876543210", "WhatsApp number": "WhatsApp number",
    "Example code e.g. CAMP10": "உதாரண code: CAMP10", "Auto-reply (optional)": "Auto-reply (விருப்பம்)",
    "Morning": "காலை", "Evening": "மாலை", "Not interested": "வேண்டாம்", "Yes, I will come": "ஆமா, வருவேன்",
    "Copy code": "Copy code", "Call clinic": "Clinic-க்கு call",
    "⚠️ Connect a number in": "⚠️ முதல்ல இதுல ஒரு number இணைங்க:", "to submit templates to Meta. You can still design them here.": "— அப்போ தான் Meta-க்கு அனுப்ப முடியும். Design இங்கயே பண்ணலாம்.",
    "Header example, e.g. Kumar": "Header உதாரணம், உதா: Kumar", "Examples for {{1}}, {{2}}…  e.g. Kumar, 15 Dec": "{{1}}, {{2}}…-க்கு உதாரணம்  உதா: Kumar, 15 Dec",
    "Reply STOP to unsubscribe": "Reply STOP to unsubscribe", "WhatsApp account": "WhatsApp account",
    // chats
    "Select a chat.": "ஒரு chat-ஐ தேர்ந்தெடுங்க.", "No chats yet. Incoming WhatsApp messages appear here.": "இன்னும் chat இல்லை. வர்ற WhatsApp messages இங்க தெரியும்.",
    "Type a reply…": "பதில் type பண்ணுங்க…", "Send": "அனுப்பு", "⏸ Pause AI (take over manually)": "⏸ AI-ஐ நிறுத்து (நானே பதில் சொல்றேன்)",
    "▶ Resume AI bot for this chat": "▶ இந்த chat-க்கு AI bot-ஐ மறுபடி on", " · bot/agent": " · bot/agent",
    // contacts
    "📱 Import phone contacts": "📱 Phone contacts import", "File (.vcf / Google .csv / Excel)": "File (.vcf / Google .csv / Excel)",
    "Put them in group (optional)": "Group-ல சேர்க்க (விருப்பம்)", "e.g. Patients, Rotary members": "உதா: Patients, Rotary members",
    "Import contacts": "Contacts import பண்ணு", "Or pick directly from this phone": "அல்லது இந்த phone-லிருந்து நேரா select",
    "Group name (optional)": "Group பெயர் (விருப்பம்)", "📇 Pick contacts": "📇 Contacts select",
    "Copy": "Copy", "Copied": "Copy ஆச்சு", "All": "எல்லாம்", "Group name": "Group பெயர்",
    "+ Add selected to group": "+ Select ஆனவங்களை group-ல சேர்", "Remove from group": "Group-லிருந்து நீக்கு", "Delete": "நீக்கு",
    "Groups": "Groups", "Added": "சேர்த்தது", "No contacts yet — import above.": "இன்னும் contacts இல்லை — மேல import பண்ணுங்க.",
    "None selected": "யாரும் select ஆகல", "☐ Unselect all": "☐ எல்லாம் நீக்கு", "Clear": "Clear",
    "Select contacts first": "முதல்ல contacts-ஐ select பண்ணுங்க", "🚫 yes": "🚫 ஆமா", "Joined": "Joined",
    "Set": "Set", "WA_DISPLAY_NUMBER": "WA_DISPLAY_NUMBER", "(your business WhatsApp number) in": "(உங்க business WhatsApp number) — இதுல:",
    "to get the join link & QR.": "— அப்போ join link, QR கிடைக்கும்.",
    // numbers
    "ℹ️ Before connecting": "ℹ️ இணைக்கறதுக்கு முன்னாடி", "Use the": "பயன்படுத்துங்க:",
    "(not normal WhatsApp), version 2.24.17 or newer.": "(சாதாரண WhatsApp இல்லை), version 2.24.17 அல்லது புதுசு.",
    "Keep the phone online and the app open for 24 hours after connecting (chat history sync).": "இணைச்சதுக்கு அப்புறம் 24 மணி நேரம் phone online-லயும் app திறந்தும் இருக்கணும் (chat history sync).",
    "Messages you send from the phone app stay free; campaigns from here are charged by Meta.": "Phone app-லிருந்து அனுப்புறது free; இங்கிருந்து அனுப்புற campaigns-க்கு Meta கட்டணம்.",
    "To disconnect later: WhatsApp Business app → Settings → Account → Business Platform.": "பின்னாடி disconnect பண்ண: WhatsApp Business app → Settings → Account → Business Platform.",
    "QR connect is not enabled yet — ask your provider. You can still add a number manually below.": "QR இணைப்பு இன்னும் on ஆகல — உங்க provider-கிட்ட கேளுங்க. கீழே manual-ஆ number சேர்க்கலாம்.",
    "📱 Connect a number with QR (Coexistence)": "📱 QR மூலம் number இணைக்க (Coexistence)",
    "📷 Connect WhatsApp Business app (QR)": "📷 WhatsApp Business app இணை (QR)", "➕ New number (API only)": "➕ புது number (API மட்டும்)",
    "Needs: WhatsApp Business app 2.24.17+, and your Meta app approved as a": "தேவை: WhatsApp Business app 2.24.17+, உங்க Meta app",
    "(or use a partner like WATI / 360dialog). Coexistence numbers send up to 20 messages/second.": "-ஆ approve ஆகியிருக்கணும் (அல்லது WATI / 360dialog மாதிரி partner). Coexistence number ஒரு வினாடிக்கு 20 messages வரை.",
    "Tech Provider": "Tech Provider", "Number": "Number", "Type": "வகை", "Quality": "Quality", "default": "default",
    "API only": "API மட்டும்", "📱 App + API": "📱 App + API", "↻ Check": "↻ Check", "Make default": "Default ஆக்கு",
    "Sync chats": "Chats sync", "No numbers yet. Connect with QR above, or add manually below.": "இன்னும் number இல்லை. மேல QR மூலம், அல்லது கீழே manual-ஆ சேருங்க.",
    "➕ Add a number manually": "➕ Manual-ஆ number சேர்", "Phone number ID *": "Phone number ID *",
    "WhatsApp Business Account ID": "WhatsApp Business Account ID", "Access token": "Access token", "Add number": "Number சேர்",
    "Clinic / Rotary / Shop": "Clinic / Rotary / Shop", "WhatsApp → API Setup": "WhatsApp → API Setup",
    "System user permanent token": "System user permanent token", "Rename": "பெயர் மாற்று",
    "Facebook window opened…": "Facebook window திறந்திருக்கு…", "Not completed.": "முடியல.", "Connecting number…": "Number இணைக்குது…",
    "Facebook SDK not loaded (needs HTTPS & internet).": "Facebook SDK load ஆகல (HTTPS & internet வேணும்).",
    "Number added.": "Number சேர்ந்தது.", "Status updated from Meta.": "Meta-லிருந்து status update ஆனது.",
    // bot
    "🤖 AI chatbot settings": "🤖 AI chatbot settings", "Auto-reply to incoming messages with AI": "வர்ற messages-க்கு AI தானா பதில் சொல்லணும்",
    "Bot instructions + business knowledge": "Bot-க்கு வழிமுறை + business விவரங்கள்",
    "Put your timings, services, prices, FAQs, address here. The bot answers only from this. Customers can reply STOP to opt out.": "உங்க timings, services, விலை, FAQ, address இங்க எழுதுங்க. Bot இதை வச்சு மட்டும் பதில் சொல்லும். Customers STOP அனுப்பி opt-out பண்ணலாம்.",
    "Save": "Save", "Test the bot": "Bot-ஐ test பண்ணு", "Ask": "கேள்", "Bot settings saved.": "Bot settings save ஆச்சு.",
    "(No reply — check AI_PROVIDER and API key in .env)": "(பதில் வரல — AI key setting-ஐ check பண்ணுங்க)",
    // renew / account (auth page)
    "Plan & renewal": "Plan & renewal", "Plan expired": "Plan முடிஞ்சது", "Status": "நிலை", "Active": "Active", "Expired": "முடிஞ்சது",
    "Valid till": "Valid till", "Expired on": "முடிஞ்ச தேதி", "Serial key": "Serial key", "Activate key": "Key activate பண்ணு",
    "Renewal history": "Renewal வரலாறு", "Date": "தேதி", "Change password": "Password மாற்று", "Current password": "இப்போ இருக்கிற password",
    "New password": "புது password", "← Back to dashboard": "← Dashboard-க்கு திரும்ப", "Login": "Login", "Username": "Username", "Password": "Password",
    "Need a key? Contact:": "Key வேணுமா? தொடர்பு:", "Password changed.": "Password மாறிடுச்சு.", "Wrong username or password.": "Username அல்லது password தப்பு.",
    "Campaigns, AI bot and scheduled messages are paused. Enter a new serial key to continue — all your data is safe.": "Campaigns, AI bot, schedule எல்லாம் நின்னிருக்கு. தொடர புது serial key போடுங்க — உங்க data எல்லாம் பாதுகாப்பா இருக்கு.",
    "உங்க seller கொடுத்த username, password-ஐ போடுங்க.": "உங்க seller கொடுத்த username, password-ஐ போடுங்க.",
    "Invalid serial key.": "தப்பான serial key.", "This serial key has already been used.": "இந்த serial key ஏற்கனவே use ஆகிடுச்சு.",
    "Demo key can be used only once per account. Please buy a full serial key.": "Demo key ஒரு account-க்கு ஒரு தடவை தான். Full serial key வாங்குங்க.",
    "⚠️ No WhatsApp number connected yet. Go to": "⚠️ இன்னும் WhatsApp number இணைக்கல. இங்க போங்க:",
    "→ connect with QR, or add your Phone number ID & token.": "→ QR மூலம் இணைங்க, அல்லது Phone number ID & token சேருங்க.",
    "Powered by": "Powered by",
    "Header": "Header", "🔤 Text": "🔤 Text", "🖼️ Photo": "🖼️ Photo", "🎬 Video": "🎬 Video", "📄 PDF / Document": "📄 PDF / Document",
    "Zoom": "Zoom", "Original": "Original", "⬛ 1:1 Instagram": "⬛ 1:1 Instagram", "▯ 4:5 Instagram": "▯ 4:5 Instagram",
    "📱 9:16 Story": "📱 9:16 Story", "🖥️ 16:9 Wide": "🖥️ 16:9 அகலம்", "Photo": "Photo",
    "⭐ 6 buttons (Call · WhatsApp · Website · 2 Reply · Don't disturb)": "⭐ 6 buttons (Call · WhatsApp · Website · 2 Reply · Don't disturb)",
    "🚫 Don't disturb": "🚫 Don't disturb", "✅ Allow again": "✅ மறுபடி அனுமதி", "🚫 Mark Don't disturb": "🚫 Don't disturb-ஆ மார்க் பண்ணு",
    "📎 Send file": "📎 File அனுப்பு", "Caption (optional)": "Caption (விருப்பம்)", "skipped": "skip ஆனது", "Do not disturb": "Don't disturb",
    "(Meta bills your WhatsApp account directly)": "(Meta உங்க WhatsApp account-ல நேரா வசூலிக்கும்)",
    "Interested": "Interested", "Send details": "Send details", "Add payment method": "Add payment method",
    "Billing & payments → Payment methods → WhatsApp Business accounts": "Billing & payments → Payment methods → WhatsApp Business accounts",
    "🎁 Welcome offer": "🎁 Welcome offer", "🎉 Festival greetings": "🎉 பண்டிகை வாழ்த்து", "📅 Appointment reminder": "📅 Appointment நினைவூட்டல்",
    "📱 Contacts import": "📱 Contacts import", "Visit website": "Website பாருங்க",
    "Choose a file to send.": "அனுப்ப ஒரு file-ஐ select பண்ணுங்க.", "This file type can't be sent on WhatsApp.": "இந்த file வகையை WhatsApp-ல அனுப்ப முடியாது.",
    "Payment method marked as added. 👍": "Payment method சேர்த்ததா குறிச்சாச்சு. 👍", "Test message sent — check that phone. ✅": "Test message போச்சு — அந்த phone-ஐ பாருங்க. ✅",
    "Enter your phone number and choose a template.": "உங்க phone number போட்டு template-ஐ தேர்ந்தெடுங்க.",
    "Image: this file type is not allowed by WhatsApp.": "Photo: இந்த file வகையை WhatsApp ஏத்துக்காது.", "Image must be JPG or PNG.": "Photo JPG அல்லது PNG-ஆ இருக்கணும்.",
    "Video: this file type is not allowed by WhatsApp.": "Video: இந்த file வகையை WhatsApp ஏத்துக்காது.", "Document: this file type is not allowed by WhatsApp.": "Document: இந்த file வகையை WhatsApp ஏத்துக்காது.",
    "Delete selected contacts?": "Select ஆன contacts-ஐ நீக்கணுமா?",
    "Remove this number from the software? (It stays on WhatsApp)": "இந்த number-ஐ software-லிருந்து நீக்கணுமா? (WhatsApp-ல அப்படியே இருக்கும்)",
    "Hindi": "Hindi", "Tamil (ta)": "தமிழ் (ta)", "English (en)": "English (en)", "English US (en_US)": "English US (en_US)", "Hindi (hi)": "Hindi (hi)"
  };
  // Tamil originals in the page that should become English in English mode (ta -> en)
  const R = {
    "— முதல்ல": "— first finish",
    "முடிங்க. அது முடிஞ்சதும் இது திறக்கும்.": ". This opens after that.",
    "முடிஞ்சது.": "is done.",
    "உங்க template Meta approval-க்கு போயிருக்கு. பொதுவா சில நிமிஷம் முதல் 24 மணி நேரம். Approve ஆனதும்": "Your template is waiting for Meta approval — usually a few minutes to 24 hours. Once approved,",
    "திறக்கும்.": "opens.",
    "Meta-ல payment method சேர்க்கணும்": "Add a payment method in Meta",
    "— Meta கட்டணம் உங்க Meta account-லயே நேரா போகும். Business settings → Billing & payments → card சேர்த்து, இங்க ✓ அழுத்துங்க.": "— Meta bills your own Meta account directly. Business settings → Billing & payments → add a card, then tap ✓ here.",
    "Meta Business திற": "Open Meta Business",
    "✓ சேர்த்துட்டேன்": "✓ Done, added",
    "Template எழுத நேரமில்லையா? ஒரே தொடுதலில் ready-made template.": "No time to write one? Ready-made templates in one tap.",
    "📲 App-ஆ install பண்ணலாம்": "📲 Install as an app",
    "உங்க seller கொடுத்த username, password-ஐ போடுங்க.": "Enter the username and password from your seller.",
    "உங்க username, password-ஐ போடுங்க.": "Enter your username and password.",
    "இந்த browser-ல நேரடி pick வசதி இல்லை. மேலே இருக்கிற .vcf upload-ஐ பயன்படுத்துங்க.": "This browser can't pick contacts directly. Use the .vcf upload above.",
    "e.g. உங்கள் கிளினிக் எத்தனை மணிக்கு திறக்கும்?": "e.g. What time does your clinic open?",
    "e.g. நன்றி! உங்கள் பெயரை பதிவு செய்தோம்.": "e.g. Thank you! We have registered your name.",
    "(optional — காலியா விட்டா template-ல இருக்கிறதே போகும்)": "(optional — if empty, the template's own file is sent)",
    "-க்கு போய் முதல் bulk message அனுப்புங்க.": "and send your first bulk message.",
    "3-க்கு மேல buttons இருந்தா WhatsApp-ல \"See all options\" menu-க்குள்ள காட்டும்.": "With more than 3 buttons, WhatsApp shows them under a \"See all options\" menu.",
    "Approve ஆன template-ஐ உங்க number-க்கு அனுப்பி பாருங்க.": "Send an approved template to your own number.",
    "Contacts சேருங்க": "Add contacts", "Facebook மூலம் WhatsApp number இணைங்க": "Connect your WhatsApp number with Facebook",
    "Meta Business-ல:": "In Meta Business:", "Meta-ல payment method சேருங்க": "Add a payment method in Meta",
    "Phone contacts (.vcf), Google contacts அல்லது Excel.": "Phone contacts (.vcf), Google contacts or Excel.",
    "Photo 5 MB · Video / Audio 16 MB · Document 100 MB. Customer கடைசியா message அனுப்பி 24 மணி நேரத்துக்குள்ள மட்டும்.": "Photo 5 MB · Video / Audio 16 MB · Document 100 MB. Only within 24 hours of the customer's last message.",
    "Ready-made templates (உங்க business பெயரோட, \"Interested\" + \"🚫 Don't disturb\" buttons-ஓட). Meta approve பண்ண சில நிமிடம் – சில மணி நேரம் ஆகும்.": "Ready-made templates (with your business name and \"Interested\" + \"🚫 Don't disturb\" buttons). Meta approval takes a few minutes to a few hours.",
    "contacts இருக்கு.": "contacts saved.", "அல்லது photo / video / PDF-ஓட சொந்த template →": "or your own template with a photo / video / PDF →",
    "உங்க number, உதா: 9876543210": "Your number, e.g. 9876543210", "உங்க phone-க்கு test message": "Test message to your phone",
    "ஒரு button அழுத்தி Facebook-ல login பண்ணுங்க. WhatsApp Business app-ல இருக்கிற உங்க number-ஐ QR scan மூலமோ, புது number-ஐ OTP மூலமோ இணைக்கலாம். Meta account இல்லைன்னா அந்த window-லயே உருவாக்கிடலாம்.": "Press one button and log in with Facebook. Connect your WhatsApp Business app number by QR scan, or a new number by OTP. No Meta account? Create one in the same window.",
    "படத்தை இழுத்து நகர்த்தலாம். JPG / PNG · 5 MB வரை (தானா சுருக்கும்).": "Drag the picture to move it. JPG / PNG · up to 5 MB (compressed automatically).",
    "முதல் message template — ஒரே தொடுதல்": "First message template — one tap",
    "ℹ️ Audio-வை WhatsApp template-ல வைக்க முடியாது (Meta விதி). Audio-வை Chats-ல customer-க்கு நேரா அனுப்பலாம்.": "ℹ️ WhatsApp templates can't carry audio (Meta rule). Send audio directly to a customer in Chats.",
    "→ உங்க account →": "→ your account →", "✓ சேர்த்துட்டேன்": "✓ I've added it", "🎉 எல்லாம் ready!": "🎉 All ready! Go to",
    "💳 Meta Business திற": "💳 Open Meta Business", "📎 Photo / Video / Audio / PDF அனுப்ப": "📎 Send photo / video / audio / PDF",
    "📨 Test அனுப்பு": "📨 Send test", "📷 Facebook-ல connect (WhatsApp Business app number)": "📷 Connect with Facebook (WhatsApp Business app number)",
    "🚀 5 படியில் ready ஆகிடலாம்": "🚀 Ready in 5 steps", "➕ புது number": "➕ New number",
    "சரி, இனி உங்களுக்கு இந்த messages அனுப்ப மாட்டோம். 🙏": "Okay, we won't send you these messages again. 🙏",
    "முதல்ல template உருவாக்குங்க": "Create a template first",
    "Facebook connect இன்னும் on ஆகல — உங்க provider-கிட்ட கேளுங்க, அல்லது": "Facebook connect is not enabled yet — ask your provider, or",
    "manual-ஆ சேருங்க": "add it manually",
    "Campaign messages-க்கான கட்டணத்தை Meta உங்க WhatsApp account-லயே நேரா வசூலிக்கும் — இந்த software மூலம் இல்லை. Card ஒரு தடவை சேர்த்தா போதும்.": "Meta charges campaign messages directly to your WhatsApp account — not through this software. Add a card once.",
    "🖼️ இந்த campaign-க்கு வேற photo": "🖼️ A different photo for this campaign", "🎬 இந்த campaign-க்கு வேற video": "🎬 A different video for this campaign",
    "📄 இந்த campaign-க்கு வேற PDF / document": "📄 A different PDF / document for this campaign",
    "Key வேணுமா? Contact:": "Need a key? Contact:"
  };
  const P = [
    [/^(-?\d+) days left$/, "$1 நாள் மீதம்"], [/^(\d+) month\(s\)$/, "$1 மாதம்"], [/^Demo (\d+) day\(s\)$/, "Demo $1 நாள்"],
    [/^(↩|📞|💬|↗|⧉) (.+)$/, (m, i, x) => i + " " + (D[x] !== undefined ? D[x] : x)], [/^(-?\d+) day\(s\)$/, "$1 நாள்"],
    [/^Sent (\d+) · Failed (\d+) · Total (\d+)$/, "அனுப்பியது $1 · தோல்வி $2 · மொத்தம் $3"],
    [/^Contacts \((\d+)\)$/, "Contacts ($1)"], [/^Your numbers \((\d+)\)$/, "உங்க numbers ($1)"],
    [/^☑ Select all \((\d+)\)$/, "☑ எல்லாம் select ($1)"], [/^(\d+) selected$/, "$1 பேர் select"],
    [/^(\d+) responded of (\d+)$/, "$2 பேருக்கு அனுப்பியதில் $1 பேர் பதில்"],
    [/^(\d+) new, (\d+) updated, (\d+) invalid$/, "$1 புதுசு, $2 update, $3 தப்பு"],
    [/^(\d+) contacts updated\.$/, "$1 contacts update ஆனது."],
    [/^Imported: (\d+) new, (\d+) already saved \(updated\), (\d+) invalid numbers skipped\.$/, "Import ஆனது: $1 புதுசு, $2 ஏற்கனவே இருந்தது (update), $3 தப்பான நம்பர் skip."],
    [/^Campaign started: (\d+) numbers queued, (\d+) skipped \(invalid \/ duplicate \/ opted-out\)\.(?: \+(\d+) added to (\d+) numbers\.)?$/,
     (m, a, b, cc, n) => `Campaign ஆரம்பிச்சாச்சு: ${a} நம்பர் வரிசையில், ${b} skip (தப்பு / duplicate / opt-out).` + (cc ? ` ${n} நம்பருக்கு +${cc} சேர்த்தது.` : "")],
    [/^Campaign scheduled for (.+?) \((.+?)\)\. (\d+) numbers queued, (\d+) skipped.*$/, "Campaign schedule ஆச்சு: $1. $3 நம்பர் வரிசையில், $4 skip. அந்த நேரத்தில் app ஓடணும் — தானா அனுப்பும்."],
    [/^Template '(.+)' sent to Meta for approval \((.+)\)\.$/, "Template '$1' Meta approval-க்கு போச்சு ($2)."],
    [/^Synced (\d+) templates from Meta\.(.*)$/, "Meta-லிருந்து $1 templates sync ஆனது.$2"],
    [/^🚫 Don't disturb · (\d+)$/, "🚫 Don't disturb · $1"], [/^💰 Approx\. Meta cost: (\d+) × ₹([\d.]+) ≈$/, "💰 Meta கட்டண மதிப்பீடு: $1 × ₹$2 ≈"],
    [/^🚀 Setup (\d)\/5$/, "🚀 Setup $1/5"], [/^Template '(.+)': sent to Meta \((.+)\)$/, "Template '$1': Meta-க்கு போச்சு ($2)"],
    [/^(Image|Video|Document) must be under (\d+) MB\.$/, (m, k, n) => ({Image: "Photo", Video: "Video", Document: "Document"}[k]) + ` ${n} MB-க்குள் இருக்கணும்.`],
    [/^Test failed: (.+)$/, "Test தோல்வி: $1"], [/^Upload failed: (.+)$/, "Upload தோல்வி: $1"],
    [/^Send failed: (.+)$/, "அனுப்ப முடியல: $1"], [/^✅ Connected: (.+)$/, "✅ இணைஞ்சது: $1"],
    [/^(.+) added\. Valid till (.+)\.$/, "$1 சேர்ந்தது. $2 வரை valid."], [/^Contact picker not available here: (.*)$/, "இங்க contact picker இல்லை: $1"],
    [/^Cancelled at: (.*)$/, "இந்த இடத்தில் cancel ஆனது: $1"]
  ];
  const X = window.I18N_EXTRA || {};                         // page-specific additions (e.g. demo pages)
  Object.assign(D, X.D || {}); Object.assign(R, X.R || {}); P.push(...(X.P || []));
  const norm = s => s.trim().replace(/\s+/g, " ");
  const T = s => {
    const k = norm(s); if (!k) return s;
    let out = D[k];
    if (out === undefined) for (const [re, rep] of P) { if (re.test(k)) { out = k.replace(re, rep); break; } }
    if (out === undefined) return s;
    const lead = s.match(/^\s*/)[0], trail = s.match(/\s*$/)[0]; return lead + out + trail;
  };
  const PR0 = [[/^அடுத்து: Step (\d) · (.+) →$/, "Next: Step $1 · $2 →"], [/^(\d) \/ 5 முடிஞ்சது$/, "$1 / 5 done"], [/^✓ (\d+) number இணைஞ்சிருக்கு$/, "✓ $1 number(s) connected"],
               [/^இப்போதைய மதிப்பீடு: marketing message ≈ ₹([\d.]+)(?:, utility ≈ ₹([\d.]+))? ஒவ்வொன்றுக்கும்\.$/, (m, a, b) => `Current estimate: marketing ≈ ₹${a}` + (b ? `, utility ≈ ₹${b}` : "") + " per message."]];
  const E = s => {
    const k = norm(s); let out = R[k];
    if (out === undefined) for (const [re, rep] of PR0.concat(X.PR || [])) { if (re.test(k)) { out = k.replace(re, rep); break; } }
    if (out === undefined) return s;
    const lead = s.match(/^\s*/)[0], trail = s.match(/\s*$/)[0]; return lead + out + trail;
  };
  const ATTRS = ["placeholder", "title", "aria-label"];
  const orig = new WeakMap(), mine = new WeakMap();
  let lang = "ta", busy = false;
  try { lang = localStorage.getItem("lang") || (document.cookie.match(/(?:^|; )lang=(ta|en)/) || [])[1] || document.documentElement.dataset.lang || "ta"; } catch (e) {}

  function textNode(n) {
    if (!orig.has(n)) orig.set(n, n.data);
    const o = orig.get(n), v = lang === "ta" ? T(o) : E(o);
    if (n.data !== v) { n.data = v; mine.set(n, v); }
  }
  function el(e) {
    if (e.dataset && e.dataset.en !== undefined) {               // whole-block bilingual
      if (e.dataset.ta === undefined) e.dataset.ta = e.innerHTML;
      const v = lang === "en" ? e.dataset.en : e.dataset.ta;
      if (e.innerHTML !== v) e.innerHTML = v;
      return true;
    }
    for (const a of ATTRS) if (e.hasAttribute && e.hasAttribute(a)) {
      const key = "o" + a.replace(/-/g, "");
      if (e.dataset[key] === undefined) e.dataset[key] = e.getAttribute(a);
      const o = e.dataset[key]; e.setAttribute(a, lang === "ta" ? T(o) : E(o));
    }
    return false;
  }
  function walk(root) {
    if (root.nodeType === 3) { const p = root.parentNode; if (!skip(p) && !(p.closest && p.closest("[data-en]"))) textNode(root); return; }
    if (root.nodeType !== 1 || skip(root)) return;
    if (el(root)) return;
    for (const c of Array.from(root.childNodes)) walk(c);
  }
  const skip = e => !e || /^(SCRIPT|STYLE|TEXTAREA|CODE)$/.test(e.nodeName) ||
    (e.closest && (e.closest("[data-noi18n],.thread,.msg,.list small") || (e.parentElement && e.parentElement.closest("[data-en]"))));
  function apply() {
    busy = true; document.documentElement.lang = lang; walk(document.body); busy = false;
    document.querySelectorAll(".langsw button").forEach(b => b.classList.toggle("on", b.dataset.l === lang));
  }
  function set(l) {
    lang = l; try { localStorage.setItem("lang", l); } catch (e) {}
    document.cookie = "lang=" + l + ";path=/;max-age=31536000;SameSite=Lax"; apply();
  }
  window.T = s => (lang === "ta" ? T(s) : E(s));
  window.setLang = set;
  new MutationObserver(ms => {
    if (busy) return; busy = true;
    for (const m of ms) {
      if (m.type === "childList") m.addedNodes.forEach(n => walk(n));
      else if (m.type === "characterData" && !skip(m.target.parentNode) && mine.get(m.target) !== m.target.data) {
        orig.set(m.target, m.target.data); textNode(m.target); }
    }
    busy = false;
  }).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  document.addEventListener("click", e => { const b = e.target.closest(".langsw button"); if (b) set(b.dataset.l); });
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", apply); else apply();
})();
