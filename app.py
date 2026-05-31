import streamlit as st
from sqlalchemy import create_engine, text
import pandas as pd
import requests

# --- 1. Database Connection Setup ---
@st.cache_resource
def get_connection(sql_url: str):
    """Create and cache a PostgreSQL connection using SQLAlchemy."""
    try:
        engine = create_engine(sql_url)
        conn = engine.connect()
        st.success("✅ Connected to database successfully!")
        return conn
    except Exception as e:
        st.error(f"❌ Database connection failed: {e}")
        return None


def update_percent_change_all(conn, slug: str):
    """
    Updates percent_change_all for the given slug in _crypto_master table.
    Formula: ((price - inception_price)/inception_price) * 100
    """
    try:
        query = text("""
            UPDATE _crypto_master
            SET percent_change_all = ((price - inception_price)/inception_price) * 100
            WHERE slug = :slug
        """)
        
        with conn.begin():  # ensures commit/rollback is handled properly
            result = conn.execute(query, {"slug": slug})
        
        if result.rowcount > 0:
            st.success(f"✅ Updated percent_change_all for slug: {slug}")
        else:
            st.warning(f"⚠️ No rows updated. Slug '{slug}' not found.")
            
    except Exception as e:
        st.error(f"❌ Error updating percent_change_all: {e}")

def update_percent_change_1year(conn, slug: str):
    """
    Updates update_percent_change_1year for the given slug in _crypto_master table.
    Formula: ((price - last_year_price)/last_year_price) * 100
    """
    try:
        query = text("""
            UPDATE _crypto_master
            SET percent_change_1year = ((price - last_year_price)/last_year_price) * 100
            WHERE slug = :slug
        """)
        
        with conn.begin():  # ensures commit/rollback is handled properly
            result = conn.execute(query, {"slug": slug})
        
        if result.rowcount > 0:
            st.success(f"✅ Updated percent_change_1year for slug: {slug}")
        else:
            st.warning(f"⚠️ No rows updated. Slug '{slug}' not found.")
            
    except Exception as e:
        st.error(f"❌ Error updating percent_change_all: {e}")

def update_last_year_price(conn, slug: str):
    """
    Update the last year price
    """

    try:
        table_name = slug  # e.g., "bitcoin_prices"
        query = text(f"""
            SELECT 
                price AS last_year_price,
                time_interval,
                cmc_id
            FROM {table_name}
            WHERE time_interval = (
                SELECT MIN(time_interval)
                FROM {table_name}
                WHERE time_interval::date = (CURRENT_DATE - INTERVAL '1 year')::date
                UNION ALL
                SELECT MIN(time_interval)
                FROM {table_name}
                ORDER BY 1
                LIMIT 1
            );
        """)

        with conn.begin():  # ensures commit/rollback is handled properly
            result = conn.execute(query)
            rows =  result.fetchone()
            
            if rows:
                last_year_price = rows[0]  # Decimal('0.003583668361671293')
                print(f"Last year price for {slug}:", last_year_price)

                update_query = text("""
                    UPDATE _crypto_master
                    SET last_year_price = :price
                    WHERE slug = :slug
                """)

                conn.execute(update_query, {"price": last_year_price, "slug": slug})
                print(f"Updated {slug} successfully.")

            else:
                print(f"No data found for {slug}.")

    except Exception as e:
        st.error(f"❌ Error updating update_last_year_price: {e}")


def update_inception_price(conn, slug: str):
    """
    Update the Inception Price
    """

    try:
        table_name = slug

        query = text(f"""
            SELECT
                COALESCE(price, close) AS price
                FROM (
                    SELECT DISTINCT ON (time_interval::date)
                    time_interval,
                    price,
                    close,
                    volume_24h,
                    circulating_supply,
                    market_cap
                    FROM {table_name}
                    WHERE price IS NOT NULL OR "close" IS NOT NULL
                    ORDER BY time_interval::date ASC, time_interval ASC
                ) AS subquery
                LIMIT 1
        """)

        with conn.begin():  # ensures commit/rollback is handled properly
            result = conn.execute(query)
            rows =  result.fetchone()
            
            if rows:
                inception_price = rows[0]  # Decimal('0.003583668361671293')
                print(f"Last inception price for {slug}:", inception_price)

                update_query = text("""
                    UPDATE _crypto_master
                    SET inception_price = :price
                    WHERE slug = :slug
                """)

                conn.execute(update_query, {"price": inception_price, "slug": slug})
                print(f"Updated {slug} successfully.")

            else:
                print(f"No data found for {slug}.")

    except Exception as e:
        st.error(f"❌ Error updating update_inception_price: {e}")
def deactivate_coin(conn, slug: str):
    """Set is_active and live_crypto to false for a given slug."""
    try:
        query = text("""
            UPDATE _crypto_master
            SET is_active = false,
                live_crypto = false
            WHERE slug = :slug
        """)
        with conn.begin():
            result = conn.execute(query, {"slug": slug})

        if result.rowcount > 0:
            st.success(f"🚫 Coin '{slug}' has been deactivated successfully!")
        else:
            st.warning(f"⚠️ No rows updated. Slug '{slug}' not found.")
    except Exception as e:
        st.error(f"❌ Error deactivating coin: {e}")

def activate_coin(conn, slug: str):
    """Set is_active and live_crypto to false for a given slug."""
    try:
        query = text("""
            UPDATE _crypto_master
            SET is_active = true,
                live_crypto = true
            WHERE slug = :slug
        """)
        with conn.begin():
            result = conn.execute(query, {"slug": slug})

        if result.rowcount > 0:
            st.success(f"🚫 Coin '{slug}' has been activated successfully!")
        else:
            st.warning(f"⚠️ No rows updated. Slug '{slug}' not found.")
    except Exception as e:
        st.error(f"❌ Error deactivating coin: {e}")

def insert_nvt_ratio(conn, slug: str):
    """Insert NVT Ratio"""
    try:
        table_name = slug

        query = text(f"""
            WITH sub AS (
                                SELECT DISTINCT ON (DATE(time_interval))
                                    market_cap,
                                    avg_year_vol,
                                    time_interval
                                FROM {table_name}
                                WHERE  
                                    avg_year_vol IS NOT NULL
                                    AND market_cap IS NOT NULL
                                    AND avg_year_vol <> 0
                                ORDER BY DATE(time_interval) DESC, time_interval DESC
                            ),
                            calculated AS (
                                SELECT 
                                    market_cap,
                                    avg_year_vol,
                                    time_interval,
                                    CASE 
                                        WHEN avg_year_vol = 0 THEN 0
                                        ELSE market_cap / avg_year_vol
                                    END AS nvt_ratio_value
                                FROM sub
                            )
                            SELECT 
                                market_cap,
                                avg_year_vol,
                                nvt_ratio_value,
                                time_interval
                            FROM calculated
                            ORDER BY DATE(time_interval) DESC, time_interval DESC;
        """)

        with conn.begin():  # ensures commit/rollback is handled properly
            result = conn.execute(query)
        
        if result.rowcount > 0:
            st.success(f"✅ Updated nvt_ratio for slug: {slug}")
        else:
            st.warning(f"⚠️ No rows updated. Slug '{slug}' not found.")
            
    except Exception as e:
        st.error(f"❌ Error updating nvt ratio coin: {e}")

def insert_coin_data(conn, api_key: str, cmc_id: int, icr_score: float, category_code: int):
    """
    Fetch coin data from CoinMarketCap and insert it into the _crypto_master table.
    """
    try:
        # --- API Setup ---
        API_URL = f"https://pro-api.coinmarketcap.com/v3/cryptocurrency/quotes/latest?id={cmc_id}"
        headers = {
            "Accepts": "application/json",
            "X-CMC_PRO_API_KEY": api_key,
        }

        # --- Fetch Data ---
        st.info(f"Fetching data from CoinMarketCap for CMC ID {cmc_id}...")
        response = requests.get(API_URL, headers=headers)
        data = response.json()

        # if "data" not in data or str(cmc_id) not in data["data"]:
        #     st.error("❌ Invalid response or CMC ID not found.")
        #     return

        coin_data = data["data"][0]

        # --- Parse Fields ---
        max_supply = coin_data["max_supply"]

        if max_supply == (None,):
            max_supply = "null"

        circulating_supply = coin_data["circulating_supply"]
        total_supply = coin_data["total_supply"]

        quote = coin_data["quote"][0]  # first currency (usually USD)

        cmc_id = coin_data["id"]
        name = coin_data["name"].replace("'", "''")
        symbol = coin_data["symbol"]
        slug = coin_data["slug"].replace("-", "_")
        is_active = False
        live_crypto = False

        price = quote["price"]
        percent_change_1h = quote["percent_change_1h"]
        percent_change_24h = quote["percent_change_24h"]
        percent_change_7d = quote["percent_change_7d"]
        volume_24h = quote["volume_24h"]
        market_cap_dominance = quote["market_cap_dominance"]
        fully_diluted_market_cap = quote["fully_diluted_market_cap"]
        market_cap = quote["market_cap"]

        # --- Insert into DB ---
        query = text("""
            INSERT INTO _crypto_master (
                cmc_id, name, symbol, slug, is_active, category_code, price, icr_score,
                percent_change_1h, percent_change_24h, percent_change_7d, market_cap,
                volume_24h, market_cap_dominance, fully_diluted_market_cap, live_crypto,
                max_supply, circulating_supply, total_supply
            ) VALUES (
                :cmc_id, :name, :symbol, :slug, :is_active, :category_code, :price, :icr_score,
                :percent_change_1h, :percent_change_24h, :percent_change_7d, :market_cap,
                :volume_24h, :market_cap_dominance, :fully_diluted_market_cap, :live_crypto,
                :max_supply, :circulating_supply, :total_supply
            )
        """)

        with conn.begin():
            conn.execute(query, {
                "cmc_id": cmc_id,
                "name": name,
                "symbol": symbol,
                "slug": slug,
                "is_active": is_active,
                "category_code": category_code,
                "price": price,
                "icr_score": icr_score,
                "percent_change_1h": percent_change_1h,
                "percent_change_24h": percent_change_24h,
                "percent_change_7d": percent_change_7d,
                "market_cap": market_cap,
                "volume_24h": volume_24h,
                "market_cap_dominance": market_cap_dominance,
                "fully_diluted_market_cap": fully_diluted_market_cap,
                "live_crypto": live_crypto,
                "max_supply": max_supply,
                "circulating_supply": circulating_supply,
                "total_supply": total_supply
            })

        st.success(f"✅ Inserted coin '{name}' (slug: {slug}) into _crypto_master successfully!")

    except Exception as e:
        st.error(f"❌ Error inserting coin: {e}")

# --- 3. Streamlit UI ---
st.title("🔍 Slug Function Runner (PostgreSQL + Streamlit)")

# Input for SQL URL (hidden or entered manually)
sql_url = st.text_input(
    "Enter PostgreSQL Connection URL:",
    placeholder="postgresql://onefin:QE%24%3Cs7%3DN2%7Dh3j%3Fb@onefin-website-productiondb-instance-1.cm3wf490d0pn.ap-south-1.rds.amazonaws.com/crypto_prod_db"
)

if sql_url:
    conn = get_connection(sql_url)

    if conn:
        slug = st.text_input("Enter Slug:", placeholder="e.g., bitcoin, pudgy_penguins")

        if slug:
            st.write("### Run a Function:")

            col1, col2 = st.columns([3, 1])

            with col1:
                st.write("**Update Percent Change All**")
            with col2:
                if st.button("▶ Run", key="update"):
                    with st.spinner("Updating percent_change_all..."):
                        update_percent_change_all(conn, slug) 
            col3, col4 = st.columns([3, 1])
            with col3:
                st.write("**Active the coin**")
            with col4:
                if st.button("▶ Run", key="active"):
                    with st.spinner("Making it live..."):
                        activate_coin(conn, slug)   
            col5, col6 = st.columns([3, 1])
            with col5:
                st.write("**Deactivated the coin**")
            with col6:
                if st.button("▶ Run", key="deactivate"):
                    with st.spinner("Deactivating....."):
                        deactivate_coin(conn, slug)  
            col7, col8 = st.columns([3, 1]) 
            with col7:
                st.write("**Update the last year price**")
            with col8:
                if st.button("▶ Run", key="update_last_year_price"):
                    with st.spinner("Updating....."):
                        update_last_year_price(conn, slug)  
            col9, col10 = st.columns([3, 1]) 
            with col9:
                st.write("**Update the Inception price**")
            with col10:
                if st.button("▶ Run", key="update_inception_price"):
                    with st.spinner("Updating....."):
                        update_inception_price(conn, slug)  
            col11, col12 = st.columns([3, 1]) 
            with col11:
                st.write("**Update the percent change 1 year**")
            with col12:
                if st.button("▶ Run", key="update_percent_change_1year"):
                    with st.spinner("Updating....."):
                        update_percent_change_1year(conn, slug)  

        st.write("### 🪙 Insert Coin from CoinMarketCap API")

        api_key = st.text_input("Enter CoinMarketCap API Key:", type="password", value="", placeholder="Enter your API key")
        cmc_id = st.number_input("Enter CoinMarketCap Coin ID:", min_value=1, step=1)
        category_code = st.number_input("Enter Category Code:", min_value=0, step=1)
        icr_score = st.number_input("Enter ICR Score:", min_value=0.0, step=0.1)

        if st.button("▶ Insert Coin", key="insert_coin"):
            if api_key and cmc_id and category_code and icr_score:
                with st.spinner("Fetching and inserting coin data..."):
                    insert_coin_data(conn, api_key, cmc_id, icr_score, category_code)
            else:
                st.warning("⚠️ Please fill in all fields before running.")