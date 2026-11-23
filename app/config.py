from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')
    database_url: str = 'sqlite:///./metering.db'
    api_key: str = 'local-development-only-key'
    stripe_secret_key: str = ''
    stripe_webhook_secret: str = ''
    stripe_pro_price_id: str = ''
    public_base_url: str = 'http://localhost:8000'

settings = Settings()

# Illustrative, pinned pricing (NOT a claim about current provider prices).
# All prices are integral micro-US dollars (1 USD = 1,000,000 micro-USD).
# Each rate is micro-USD per 1 million tokens; integer math uses ROUND_HALF_UP.
PRICING = {
    'input_per_million': 2_000_000,
    'cached_input_per_million': 500_000,
    'output_per_million': 8_000_000,
    'api_call': 100,
}
