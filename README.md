# Discord Bot - Antek Ashing

Discord economy and minigame bot written in Python with discord.py and MariaDB.

## 1. Project Structure

- main.py: bot entry point and cog loader
- config.py: reads environment variables for Discord token
- requirements.txt: Python dependencies
- Containerfile: container image definition
- docker-compose.yml: deployment stack for the bot and database
- .env.example: example environment variables
- dcbot.sql: optional database backup/import
- database/connection.py: database connection pool, schema setup, seed data
- database/users.py: user account, balance, daily, loan queries
- database/jobs.py: job, work, rejection cooldown queries
- database/bets.py: betting cooldown and loan penalty logic
- database/stocks.py: stock market, portfolio, buy and sell queries
- database/db_handler.py: compatibility facade exporting all database functions
- cogs/economy.py: balance, daily reward, transfer, loans, help menu
- cogs/jobs.py: jobs, work salary, job change, resign
- cogs/stocks.py: stock market, buying, selling, portfolio
- cogs/sports.py: football betting and odds API integration
- cogs/casino/__init__.py: slot, snail race, coinflip commands
- cogs/casino/mines.py: mines game UI
- cogs/cards/__init__.py: poker, blackjack, high-low, baccarat commands
- cogs/cards/helpers.py: shared card deck and hand evaluation helpers
- cogs/cards/blackjack.py: blackjack multiplayer UI
- cogs/cards/highlow.py: high-low UI
- cogs/cards/baccarat.py: baccarat UI
- cogs/cards/poker.py: poker lobby, modal, and game UI
- .github/workflows/publish.yml: builds multi-architecture image to GHCR

## 2. Fixes Included

- Added missing set_rejected_cooldown database function.
- Added missing last_rejected column and auto-migration.
- Fixed Blackjack lobby timeout to refund all player bets.
- Blocked double-start in Blackjack lobby.
- Prevented stock prices from resetting on every startup.
- Fixed help menu entry for the job change command.
- Added .dockerignore to keep secrets out of the image.
- Added .gitignore entries for .env and Python cache files.
- Updated CI to build linux/amd64 and linux/arm64 images.

## 3. Local Requirements

- Python 3.12 or newer
- MariaDB or MySQL server
- Discord bot token with message content intent enabled
- Optional The Odds API key for football betting

## 4. Local Setup

1. Copy .env.example to .env.
2. Fill in DISCORD_TOKEN and database credentials.
3. Create the database in MariaDB or MySQL.
4. Install dependencies with pip install -r requirements.txt.
5. Run python main.py.

## 5. Cosmos Server Deployment

### 5.1 Build and Publish Image

1. Commit and push changes to the main branch.
2. Wait for the GitHub Actions workflow to finish.
3. Open GitHub Packages for dcbot-antekashing.
4. Make the package public, or keep it private and configure registry credentials in Cosmos.

### 5.2 Create the Stack in Cosmos

1. Open Cosmos Server.
2. Go to Stacks.
3. Choose Add Stack or Compose.
4. Paste the contents of docker-compose.yml.
5. Set the required environment variables.
6. Deploy the stack.

### 5.3 Required Environment Variables

- DISCORD_TOKEN: Discord bot token
- DB_ROOT_PASSWORD: MariaDB root password
- DB_USER: application database user, default antek
- DB_PASSWORD: application database password
- DB_NAME: database name, default discord_bot
- ODDS_API_KEY: optional odds API key

### 5.4 Network Notes

- No inbound ports are needed.
- No Cosmos route or reverse proxy is needed.
- The bot connects outbound to Discord, Yahoo Finance, and The Odds API.
- The bot connects to MariaDB through the internal Docker network.

### 5.5 Optional Data Migration

If you have an old database backup, import dcbot.sql into the MariaDB container after the database starts.

### 5.6 Updates

1. Push changes to the main branch.
2. Wait for the new image build.
3. In Cosmos, pull the latest image and redeploy the stack.

## 6. Troubleshooting

### Bot exits at startup

Check that DISCORD_TOKEN is set and the image supports your server architecture.

### Database connection failed

Check DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, and DB_NAME. In the compose stack DB_HOST must be db.

### Cannot pull image

Make the GHCR package public or add registry credentials in Cosmos.

### Stock prices reset

The fix uses INSERT IGNORE for initial seed data, so existing prices are preserved after startup.

### Job application cooldown error

The last_rejected column is added automatically by init_db, and set_rejected_cooldown is now implemented.
