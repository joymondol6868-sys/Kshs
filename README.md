# 🎬 CINEFLIX Premium Bot

## ✨ Shortcode Format:

```
Movies:    MOV001, MOV002, MOV003...
Episodes:  EP001, EP002, EP003...
Adult:     ADT001, ADT002...
Content:   CNT001, CNT002...
```

## 📺 How It Works:

### 1. Upload to Channel
```
Upload video/photo/doc to:
- @moviedatabage (Movies → MOV)
- @seriesdatabasee (Series → EP)
- @adultdatabage (Adult → ADT)
- @Cinaflixsteem (Content → CNT)
```

### 2. Get Deep Link
```
Bot sends you:

✅ Content Saved!

🎬 Movie uploaded
📝 File: Avengers.mp4
💾 Size: 2.5 GB

🔗 Deep Link:
https://t.me/your_bot?start=MOV001

📋 Shortcode:
MOV001

Copy deep link for Google Sheet!
```

### 3. Add to Google Sheet
```
Sheet columns:
- Title: Avengers
- Link: https://t.me/your_bot?start=MOV001
```

### 4. Mini App Uses Link
```
User clicks → Deep link → Bot
→ Force join check
→ Unlock → Video!
```

## 🎯 User Flow:

```
Mini App → Click content → Deep link opens bot
→ Not joined? → Show join buttons
→ Joined? → Send video instantly!
→ Clean interface (old messages auto-deleted)
→ Same video again? → Fresh delivery!
```

## 🚀 Setup:

### Environment Variables:
```env
BOT_TOKEN=from_botfather
MONGO_URI=mongodb_connection
ADMIN_ID=your_telegram_id
MINI_APP_URL=your_mini_app
```

### Add Force Join Channels:
```
Use bot command:
/addch -1001234567890 moviedatabage
```

## ✅ Features:

✅ Clean shortcodes (MOV001, EP001)
✅ Deep links for Google Sheet
✅ Auto admin notification
✅ Force join verification
✅ Auto message cleanup
✅ Fresh delivery each time
✅ Premium & professional
✅ Fast & reliable

**Perfect for your Mini App! 🎬**
