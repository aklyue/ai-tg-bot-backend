import logging
import asyncio
from aiogram.exceptions import TelegramNetworkError
from bot.handlers.handlers import bot, dp, TELEGRAM_PROXY, MAX_PROXY_RETRIES


async def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    if TELEGRAM_PROXY:
        logging.info(f"Telegram proxy configured: {TELEGRAM_PROXY}")
    else:
        logging.warning(
            "TELEGRAM_PROXY not configured! "
            "If Telegram is blocked in your region, the bot will not be able to connect. "
            "Set TELEGRAM_PROXY in .env file (e.g., http://127.0.0.1:7890 or socks5://proxy:1080)"
        )

    connection_attempts = 0
    max_attempts_without_proxy = MAX_PROXY_RETRIES

    while True:
        try:
            print("Бот запущен...")
            await dp.start_polling(bot)
        except TelegramNetworkError as e:
            connection_attempts += 1
            error_msg = str(e)

            if "api.telegram.org" in error_msg or "Cannot connect to host" in error_msg:
                if (
                    not TELEGRAM_PROXY
                    and connection_attempts >= max_attempts_without_proxy
                ):
                    logging.error(
                        "CRITICAL: Cannot connect to Telegram API after %d attempts.\n"
                        "   Telegram may be blocked in your region.\n"
                        "   SOLUTION: Configure TELEGRAM_PROXY in .env file:\n"
                        "   - If you have a VPN with proxy: http://127.0.0.1:7890\n"
                        "   - SOCKS5 proxy: socks5://proxy-server:1080\n"
                        "   - HTTP proxy: http://proxy-server:8080\n"
                        "   After setting the proxy, restart the bot.",
                        connection_attempts,
                    )
                    await asyncio.sleep(60)
                else:
                    logging.error(
                        "Telegram network error: %s. Retry in 10 seconds... "
                        "If this persists, configure TELEGRAM_PROXY in .env",
                        error_msg,
                    )
                    await asyncio.sleep(10)
            else:
                logging.error(
                    f"Telegram network error: {error_msg}. Retry in 10 seconds..."
                )
                await asyncio.sleep(10)
        except Exception as e:
            logging.error(f"Unexpected error: {type(e).__name__}: {e}")
            await asyncio.sleep(10)


if __name__ == "__main__":
    asyncio.run(main())