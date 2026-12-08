# WhatsApp Bulk Sender + AI Chatbot

Excel-ல் நம்பர்களைப் போட்டு upload பண்ணினா, எல்லா நம்பருக்கும் WhatsApp message போகும். Customer reply பண்ணினா AI chatbot தானாக பதில் சொல்லும்.

## என்ன இருக்கு
- **Bulk send**: Excel (.xlsx) / CSV upload → எல்லாருக்கும் message
- **Personalisation**: "வணக்கம் {{1}}" → Excel-ல இருக்கிற name போட்டு அனுப்பும்
- **AI chatbot**: incoming message-க்கு Claude / OpenAI தானாக Tamil/English-ல reply
- **Live chats**: எல்லா conversation-ம் பார்க்கலாம், AI-ஐ pause பண்ணி நீங்களே reply பண்ணலாம்
- **Tracking**: sent / delivered / read / failed status
- **Opt-out**: customer "STOP" அனுப்பினா அடுத்த campaign-ல skip ஆகும்
- Duplicate & invalid numbers தானாக நீக்கும், 10-digit number-க்கு 91 சேர்க்கும்

## ஏன் Official API?
WhatsApp Web-ஐ automate பண்ணுற "bulk sender" tools-ஆல உங்க number ban ஆகும். இது Meta-வோட **official WhatsApp Business Cloud API** use பண்ணுது, அதனால safe. Rules:
1. Bulk/marketing message-க்கு Meta approve பண்ண **template** தான் அனுப்பலாம்.
2. Message பெறுபவர்கள் உங்ககிட்ட இருந்து message வர சம்மதம் (opt-in) கொடுத்திருக்கணும்.
3. Meta ஒவ்வொரு template message-க்கும் charge பண்ணும் (marketing / utility rates). Customer message அனுப்பின 24 மணி நேரத்துக்குள் chatbot reply-க்கு template தேவையில்லை.
4. புது number-க்கு ஒரு நாளைக்கு குறைந்த limit-ல start ஆகும்; நல்ல quality-ஆ இருந்தா Meta limit-ஐ தானாக உயர்த்தும்.

## Setup (ஒரு தடவை)
1. **Meta Business account** → https://business.facebook.com
2. **developers.facebook.com** → Create App → Business → *WhatsApp* product add பண்ணுங்க.
3. WhatsApp → API Setup-ல இருந்து **Phone number ID** & **Access token** copy பண்ணுங்க. (Permanent token-க்கு: Business Settings → System Users → token generate, `whatsapp_business_messaging` permission.)
4. உங்க business number-ஐ add & verify பண்ணுங்க. (அந்த number சாதாரண WhatsApp app-ல இருக்கக்கூடாது.)
5. **WhatsApp Manager → Message templates** → template create பண்ணி approve ஆக wait பண்ணுங்க. உதா:
   `வணக்கம் {{1}}, உங்களுக்கு இந்த மாதம் {{2}} சிறப்பு சலுகை!`
6. AI-க்கு: https://console.anthropic.com -ல API key (அல்லது OpenAI key).

## Run
```bash
pip install -r requirements.txt
cp .env.example .env      # keys எல்லாம் fill பண்ணுங்க
python app.py
```
1. `http://localhost:5000/superadmin` → முதல் தடவை super admin username / password உருவாக்குங்க.
2. **Serial keys** → Monthly (எத்தனை மாதம் வேணாலும்) அல்லது 1 Year keys generate பண்ணுங்க.
3. **Customers** → customer account உருவாக்குங்க (username, password, key). Login details-ஐ copy / WhatsApp-ல அனுப்புங்க.
4. Customer `http://your-site/login`-ல login பண்ணி software use பண்ணுவாங்க.

## ★ Super admin panel (விற்பனைக்கு)
- **Dashboard:** இந்த மாத sales ₹, மொத்த sales, active / expired customers, 7 நாளில் expire ஆகுறவங்க, unsold keys, கடந்த 6 மாத sales chart.
- **🎁 Demo key (free):** 1 முதல் 7 நாள் வரை (`WBA-D7-…`). ஒரு account-க்கு ஒரு தடவை மட்டும் — அதுக்கப்புறம் Monthly / 1 Year key வேணும். Dashboard-ல "Demo-ல இருக்கிறவங்க", "Demo → paid" எண்ணிக்கை தெரியும்; demo keys sales-ல சேராது. Customer panel-ல "🎁 Demo" badge, demo முடிஞ்சதும் renew page.
- **Serial keys:** Monthly key (1–36 months) / 1 Year key; ஒரே தடவையில் 500 வரை; ஒவ்வொரு key-க்கும் விலை. Status: new → sold → used. Mark sold (customer பெயர், phone, விலை), block, delete, CSV export.
- **Customers:** புது admin panel account (business, username, password auto-generate, key) → login details copy / WhatsApp-ல send. Renew (key மூலம் / புது key), password reset, suspend / activate, "Open panel" (customer panel-ஐ திறந்து support), delete.
- **Settings:** software பெயர் (brand), monthly / yearly விலை, உங்க contact (renew page-ல காட்டும்), Meta app (QR connect எல்லா customers-க்கும்), super admin password.
- ஒவ்வொரு customer-க்கும் **தனி database** (`data/account_N.db`) — ஒருத்தர் data இன்னொருத்தருக்கு தெரியாது.
- Plan முடிஞ்சா: customer-க்கு renew page மட்டும் வரும்; campaigns, schedule, AI bot நிக்கும்; data safe. புது key போட்டா மீதி நாள் + புது months சேரும்.
- 7 நாளுக்கு முன்னாடியே customer dashboard-ல "Renew" reminder வரும்.

## Chatbot-க்கு Webhook
Incoming messages வர உங்க app internet-ல public URL-ல இருக்கணும்:
- Testing: `ngrok http 5000` → கிடைக்கும் https URL
- Production: Render / Railway / ஒரு VPS-ல deploy
Meta App → WhatsApp → Configuration → Webhook:
- Callback URL: `https://YOUR-URL/webhook`
- Verify token: `.env`-ல இருக்கிற `WA_VERIFY_TOKEN`
- Subscribe: **messages**

## Excel format
| phone | name | offer |
|---|---|---|
| 9876543210 | Kumar | 20% off |

Campaign form-ல **Country code** (+91 default) select பண்ணி "Add automatically" tick போட்டா, +91 இல்லாத நம்பர்களுக்கு தானா சேரும் (9876543210, 09876543210 → 919876543210). ஏற்கனவே +91 / 91 இருந்தா மறுபடி சேர்க்காது.

Campaign form-ல "Variable columns" = `name, offer` → template-ல {{1}}=name, {{2}}=offer.
`sample_contacts.xlsx` பாருங்க.

## Buttons & Poll (Templates & Buttons page)
Template-லயே buttons சேர்க்கலாம். Software-லிருந்தே Meta-க்கு approval-க்கு அனுப்பும் (`.env`-ல `WA_BUSINESS_ACCOUNT_ID` வேணும்).
| Button | என்ன பண்ணும் |
|---|---|
| 📞 Call | அழுத்தினா உங்க number-க்கு call போகும் (1 மட்டும்) |
| 💬 WhatsApp | wa.me link — உங்க இன்னொரு WhatsApp number-ல chat திறக்கும் |
| 🔗 Website | உங்க website / booking link. கடைசியில் `{{1}}` வச்சா ஒவ்வொருவருக்கும் தனி link (Excel column) |
| ↩️ Quick reply | "Yes", "No", "Morning"… அழுத்தினா அது reply-ஆ வரும் |
| ✅ Yes/No poll, 📊 Poll | Quick reply buttons — campaign page-ல யார் என்ன அழுத்தினாங்கன்னு % results |
| 🏷️ Copy code | Coupon code copy பண்ண (Excel column-ல ஒவ்வொருவருக்கும் தனி code) |

Limits (Meta): மொத்தம் 10 buttons, link buttons 2 (Website + WhatsApp சேர்த்து), call 1.
ஒவ்வொரு quick-reply-க்கும் auto-reply வைக்கலாம் (உதா: "Yes" → "நன்றி! பதிவு செய்தோம்"). வைக்கலைன்னா AI bot பதில் சொல்லும்.
Meta-வில் ஏற்கனவே இருக்கிற templates-ஐ **Sync** button மூலம் கொண்டு வரலாம்.

## ⏰ Schedule
Campaign form-ல **Schedule for later** select பண்ணி date & time கொடுங்க. அந்த நேரம் வந்ததும் (Indian time, `APP_TIMEZONE`) தானா அனுப்பும்.
- Campaign page-ல: **Send now instead**, **Cancel**, **Reschedule**.
- App அந்த நேரத்தில் ஓடிக்கிட்டு இருக்கணும் (server-ல deploy பண்ணா 24 மணி நேரமும் ஓடும்). App restart ஆனாலும் scheduled campaigns மறக்காது; பாதியில நின்ன campaign தானா தொடரும்.

## 📱 Phone contacts & Groups (Contacts page)
- **Import:** Android Contacts → Export (.vcf), iPhone iCloud → Export vCard (.vcf), அல்லது Google Contacts → Export (Google CSV). Upload பண்ணா எல்லா நம்பரும் +91 சேர்த்து save ஆகும். Google labels / vCard categories தானா groups ஆகும்.
- **Pick from phone:** Android-ல Chrome-ல Contacts page திறந்து "Pick contacts" — நேரா select பண்ணலாம் (app HTTPS-ல இருக்கணும்).
- **Groups:** Contacts-ஐ select பண்ணி group-ல சேர்க்கலாம் (Patients, Rotary…). Campaign form-ல "Saved contacts / group" select பண்ணா Excel இல்லாமலே அந்த group-க்கு அனுப்பலாம்.
- **WhatsApp group members:** `.env`-ல `WA_DISPLAY_NUMBER` போட்டா join link + QR கிடைக்கும். அதை group-ல share பண்ணுங்க; "JOIN" அனுப்புறவங்க தானா **Joined** group-ல சேருவாங்க.

## 📞 Many numbers (Numbers page)
- ஒரே software-ல நிறைய official numbers சேர்க்கலாம் (Clinic, Rotary, Shop…). Campaign form-ல **Send from number** select பண்ணுங்க.
- Customer எந்த number-க்கு message அனுப்புறாங்களோ, AI bot / நீங்க அதே number-லிருந்து பதில் சொல்லுவீங்க.
- Meta daily limit எல்லா numbers-க்கும் சேர்த்து ஒன்று தான் — numbers சேர்த்தா limit கூடாது.
- Number சேர்க்க: **QR மூலம்** (கீழே) அல்லது **manual** (Phone number ID + token).

## 📷 QR மூலம் WhatsApp Business app number இணைக்க (Coexistence)
Phone-ல இருக்கிற WhatsApp Business app number-ஐ அப்படியே software-ல இணைக்கலாம்; phone-லயும் app use பண்ணலாம்.
1. developers.facebook.com-ல உங்க app → **Tech Provider** ஆக approve ஆகணும் (இல்லைன்னா WATI / 360dialog மாதிரி partner மூலம்).
2. App-ல **Facebook Login for Business → Configurations** → WhatsApp Embedded Signup configuration உருவாக்கி **Configuration ID** எடுங்க. Allowed domains-ல உங்க software-ன் HTTPS domain சேருங்க.
3. Software → **Numbers** page → Meta App ID, App Secret, Configuration ID save பண்ணுங்க.
4. Webhook subscribe: `messages`, `history`, `smb_message_echoes`, `smb_app_state_sync`, `account_update`.
5. **Connect WhatsApp Business app (QR)** அழுத்துங்க → Facebook login → phone number → WhatsApp Business app-ல வர்ற message திறந்து **QR scan** → முடிஞ்சது.
6. Contacts + கடந்த 6 மாத chat history தானா sync ஆகும் (24 மணி நேரத்துக்குள் — app-ஐ திறந்து வைங்க). Phone app-லிருந்து அனுப்புற messages-ம் Chats-ல தெரியும்.
- Business app 2.24.17+ வேணும். App-லிருந்து அனுப்புறது free; software-லிருந்து அனுப்புறது Meta கட்டணம். Coexistence number: 20 messages/second.
- Disconnect: phone-ல WhatsApp Business app → Settings → Account → Business Platform.

## 🎨 Customer branding (Super Admin மட்டும்)
- Super Admin → **Customers** → customer பக்கத்துல **🎨 Branding** (புது account உருவாக்கினதும் "இவங்க logo & brand அமை" button-ம் வரும்).
- **10 professional templates**, **ரெண்டு colour gradient**, **Golden / Silver / Rose gold outline**.
- **Logo editor (browser-லயே):** ✂️ Crop, 🪄 Background நீக்கு, Smooth edges, காலி இடம் நீக்கு, Undo, Original → transparent PNG (2 MB வரை).
- Save பண்ணா அந்த customer-ஓட Admin panel header-ல logo, பெயர், gradient, golden கோடு தானா வரும்; AI bot அந்த பெயர்லயே பேசும். **Customer இதை மாத்த முடியாது.**
- Super admin → Settings-ல "Powered by <உங்க brand>" footer on / off.
- WhatsApp-ல customers-க்கு தெரியுற profile photo / display name — Meta WhatsApp Manager-ல மாத்தணும்.

## 🖼️ Photo / Video / PDF templates + 6 buttons + Don't disturb
- Templates page → **Header**: Text / 🖼️ Photo / 🎬 Video / 📄 PDF-Document.
  - Photo: ⬛ 1:1 Instagram, ▯ 4:5 Instagram, 📱 9:16 Story, 🖥️ 16:9 Wide, Original — இழுத்து நகர்த்த, zoom; JPG 5 MB-க்குள் தானா சுருக்கும்.
  - Video: MP4 16 MB வரை · Document: PDF / Word / Excel / PowerPoint 100 MB வரை.
  - Meta-க்கு அனுப்பும்போது sample file Meta-வின் Resumable Upload மூலம் தானா ஏறும் (Super Admin → Settings-ல Meta App ID வேணும்).
  - Campaign அனுப்பும்போது template-ஓட file தானா போகும்; வேணும்னா campaign form-லயே வேற photo / video / PDF கொடுக்கலாம்.
  - **Audio-வை template-ல வைக்க WhatsApp அனுமதிக்காது** — Chats-ல 📎 மூலம் photo / video / audio / PDF நேரா அனுப்பலாம் (customer கடைசி message-க்கு 24 மணி நேரத்துக்குள்).
- **⭐ 6 buttons** preset: 📞 Call · 💬 WhatsApp · 🔗 Website · ↩️ Reply · ↩️ Reply · 🚫 Don't disturb (text, auto-reply எல்லாம் மாத்தலாம்). 3-க்கு மேல buttons இருந்தா WhatsApp "See all options" menu-க்குள்ள காட்டும்.
- **🚫 Don't disturb:** customer அந்த button அழுத்தினா → தானா opt-out, "DND" tag, Contacts-ல **🚫 Don't disturb** filter-ல வரும்; அடுத்த எந்த campaign-லயும் அவங்களுக்கு போகாது (ஏற்கனவே queue-ல இருந்தாலும் skip). "✅ Allow again" மூலம் மறுபடி சேர்க்கலாம். STOP அனுப்பினாலும் இதே மாதிரி.

## 🪜 Step by step வரிசை (customer panel)
மேல menu-வே 6 படி: **① Number connect → ② Meta approval → ③ Bulk send → ④ AI Bot → ⑤ Contacts → ⑥ Chats**
- Login ஆனதும் முடியாத முதல் step தானா திறக்கும் (புது customer → Number connect).
- ✓ முடிஞ்சது · மஞ்சள் எண் = அடுத்தது · 🔒 = இன்னும் திறக்கல · ⏳ = Meta approval காத்திருக்கு.
- Number இல்லாம Meta approval / Bulk send திறக்காது; template APPROVED ஆகாம Bulk send திறக்காது.
- ஒவ்வொரு step முடிஞ்சதும் "அடுத்து: Step N →" button.

## 🚀 Easy setup (customer-க்கு 5 படி)
முதல் login-ல மேல **🚀 Setup 0/5**:
1. **Facebook-ல connect** — ஒரு button; QR (WhatsApp Business app number) அல்லது புது number.
2. **Meta-ல payment method** — Meta கட்டணத்தை customer-ஓட WhatsApp account-லயே நேரா வசூலிக்கும் (Tech Provider முறையில் இதுதான் விதி); "Meta Business திற" button + வழிமுறை. Seller **Solution Partner** ஆனா credit line share பண்ணி seller-ஏ வசூலிக்கலாம்.
3. **Ready-made template** — ஒரே தொடுதல் (Welcome offer / Appointment reminder / Festival greetings), Interested + Don't disturb buttons-ஓட.
4. **Contacts import**. 5. **உங்க phone-க்கு test message**.
- Super Admin → Settings-ல Meta message rate (₹/message) போட்டா, campaign page-ல "💰 Approx. Meta cost" காட்டும்.

## 🌐 தமிழ் / English switch
- Customer Admin panel மேல வலது பக்கம் **தமிழ் | EN** — ஒரு தொடுதல்ல மொழி மாறும்; login, renew page-லயும் இருக்கு.
- ஒவ்வொரு user-ம் தனியா தேர்ந்தெடுக்கலாம்; அந்த device-ல நினைவு வச்சுக்கும் (default: தமிழ்).
- Translations `static/i18n.js`-ல இருக்கு — புது வார்த்தை சேர்க்கணும்னா அங்க `"English": "தமிழ்"` மாதிரி ஒரு வரி.
- Contacts பெயர், chat messages, template உள்ளடக்கம் மாதிரி உங்க data மாறாது.

## 📱 App icon & எல்லா device-லயும் (Super Admin → Branding)
- **App icon:** Logo-விலிருந்து / பெயர் முதல் எழுத்து / Custom icon upload / Default. Brand colours + golden ring-ஓட 512, 192, 180, 32 size icons தானா உருவாகும் (Android maskable, iPhone, computer tab).
- **Install as app (PWA):** ஒவ்வொரு customer-க்கும் சொந்த link: `https://your-site.com/a/<username>` — அவங்க பெயர், colours, logo-ஓட login page. அங்க இருந்து:
  - **Android (Chrome):** "Install" banner அல்லது ⋮ → *Install app / Add to Home screen*.
  - **iPhone / iPad (Safari):** Share ⬆ → *Add to Home Screen*.
  - **Computer (Chrome / Edge):** address bar-ல ⊕ install icon.
  - Home screen-ல அவங்க icon + பெயரோட app மாதிரி திறக்கும் (address bar இல்லாம). Internet இல்லாதப்போ friendly page காட்டும்.
- Super admin panel-ஐயும் install பண்ணலாம் (seller icon).
- எல்லா pages-ம் phone, tablet, computer screen-க்கு ஏத்த மாதிரி மாறும்.

## ☁️ Cloud-ல ஏத்த (24 மணி நேரமும் ஓட)
Install-as-app, QR connect, webhook எல்லாத்துக்கும் **HTTPS** வேணும்.
- **Render.com (எளிது):** இந்த folder-ஐ GitHub-ல போடுங்க → Render → *New → Blueprint* → repo select → `render.yaml` படி 5 GB persistent disk-ஓட deploy ஆகும். SUPERADMIN_USER / PASSWORD, ANTHROPIC_API_KEY கொடுங்க.
- **Docker / VPS:** `docker build -t wba .` → `docker run -d -p 5000:5000 -v /srv/wba-data:/data --env-file .env wba` → முன்னாடி Nginx / Caddy-ல HTTPS.
- **Railway / Heroku மாதிரி:** `Procfile` ready (`gunicorn app:app -c gunicorn.conf.py`); `DATA_DIR`-ஐ persistent volume-க்கு வைங்க.
- **ஒரே worker** (gunicorn.conf.py) — scheduler app-க்குள்ள ஓடுது; நிறைய customers-க்கு threads போதும். `data/` folder-ஐ (எல்லா customers database, logos, icons) தினமும் backup எடுங்க.

## Bot-ஐ train பண்ண
**AI Bot** page-ல உங்க business details (timing, address, services, FAQs) எழுதுங்க. Bot அதை வச்சு மட்டும் பதில் சொல்லும். "Test the bot" box-ல try பண்ணலாம்.
