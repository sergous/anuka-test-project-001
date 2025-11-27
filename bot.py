import os
import secrets
import requests
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, ConversationHandler

# States
START, ASK_GROQ, ASK_SUPABASE_URL, ASK_SUPABASE_KEY = range(4)

# Store user data
user_data = {}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("Привет! Я помогу настроить твой Anuka проект. Пришли Groq API Key (ссылка: https://console.groq.com/keys)")
    return ASK_GROQ

async def ask_groq(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user_data[update.effective_user.id] = {'groq_key': update.message.text}
    await update.message.reply_text("Теперь пришли Supabase Project URL")
    return ASK_SUPABASE_URL

async def ask_supabase_url(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user_data[update.effective_user.id]['supabase_url'] = update.message.text
    await update.message.reply_text("Пришли Supabase Service Role Key (ссылка: Supabase → Settings → API)")
    return ASK_SUPABASE_KEY

async def ask_supabase_key(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user_data[update.effective_user.id]['supabase_key'] = update.message.text
    await done_setup(update, context)
    return ConversationHandler.END

async def done_setup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = user_data[update.effective_user.id]
    groq_key = data['groq_key']
    supabase_url = data['supabase_url']
    supabase_key = data['supabase_key']
    
    # Generate webhook secret
    webhook_secret = secrets.token_hex(32)
    
    # Create .env content
    env_content = f"""GROQ_API_KEY={groq_key}
SUPABASE_PROJECT_URL={supabase_url}
SUPABASE_SERVICE_ROLE_KEY={supabase_key}
WEBHOOK_SECRET={webhook_secret}
"""
    
    # Encode to base64
    import base64
    encoded_content = base64.b64encode(env_content.encode()).decode()
    
    # GitHub API to create .env
    owner = "sergous"
    repo = "anuka-test-project-001"
    github_token = os.getenv("GITHUB_TOKEN")
    headers = {"Authorization": f"token {github_token}"}
    url = f"https://api.github.com/repos/{owner}/{repo}/contents/.env"
    payload = {
        "message": "Add .env file",
        "content": encoded_content
    }
    response = requests.put(url, headers=headers, json=payload)
    if response.status_code != 201:
        await update.message.reply_text("Ошибка создания .env")
        return
    
    # Set webhook
    webhook_url = f"{supabase_url}/functions/v1/ai-github-agent"
    webhook_payload = {
        "name": "web",
        "active": True,
        "events": ["issues"],
        "config": {
            "url": webhook_url,
            "content_type": "json",
            "secret": webhook_secret
        }
    }
    webhook_api_url = f"https://api.github.com/repos/{owner}/{repo}/hooks"
    webhook_response = requests.post(webhook_api_url, headers=headers, json=webhook_payload)
    if webhook_response.status_code != 201:
        await update.message.reply_text("Ошибка установки webhook")
        return
    
    await update.message.reply_text("Готово! Теперь я твой AI-разработчик. Говори задачу голосом.")

def main():
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    application = Application.builder().token(token).build()
    
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            ASK_GROQ: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_groq)],
            ASK_SUPABASE_URL: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_supabase_url)],
            ASK_SUPABASE_KEY: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_supabase_key)],
        },
        fallbacks=[],
    )
    
    application.add_handler(conv_handler)
    application.run_polling()

if __name__ == "__main__":
    main()