import os
import time
import requests
import pandas as pd
from bs4 import BeautifulSoup

# === CONFIGURATION ===
INPUT_FILE = "drugs_side_effects_drugs_com.csv"
OUTPUT_FILE = "drugs_side_effects_drugs_com.csv"  # overwrite same file
HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "same-origin",
    "Sec-Fetch-User": "?1",
    "Upgrade-Insecure-Requests": "1",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/141.0.0.0 Safari/537.36",
    "Sec-Ch-Ua": '"Google Chrome";v="141", "Not?A_Brand";v="8", "Chromium";v="141"',
    "Sec-Ch-Ua-Mobile": "?0",
    "Sec-Ch-Ua-Platform": '"Windows"',
}

# === FUNCTIONS ===

def get_soup(url):
    """Fetches a URL and returns BeautifulSoup object."""
    try:
        response = requests.get(url, headers=HEADERS, timeout=15)
        response.raise_for_status()
        return BeautifulSoup(response.text, "html.parser")
    except Exception as e:
        print(f"[!] Failed to fetch {url}: {e}")
        return None


def get_dosage_info_link(drug_link):
    """Given a drug link, return the dosage information link (text and href)."""
    soup = get_soup(drug_link)
    if not soup:
        return None
    dosage_a = soup.find("a", string="Dosage information")
    print (type(dosage_a))

    if not dosage_a:
        print(f"[!] No 'Dosage information' link found on {drug_link}")
        return None

    ddc_id = dosage_a.get("data-ddc_id")
    brand_id = dosage_a.get("data-brand_id")

    if not ddc_id or not brand_id:
        print(f"[!] Missing data-ddc_id or data-brand_id for {drug_link}")
        return None

    api_url = (
        f"https://www.drugs.com/api/drug/dosage-disambiguation/"
        f"?ddc_id={ddc_id}&brand_name_id={brand_id}"
    )

    try:
        api_response = requests.get(api_url, headers=HEADERS, timeout=15)
        api_response.raise_for_status()
        api_html = api_response.text
        api_soup = BeautifulSoup(api_html, "html.parser")

        divs = api_soup.find_all("div")

        for div in divs:
            div_text = div.text.strip()

            # Find the next <a> tag after this <div>
            next_a = div.find_next_sibling("p")
            if next_a:
                link_tag = next_a.find("a")
                if link_tag:
                    href = link_tag.get("href")
                    text = link_tag.text.strip()

                    # Example: filter for the one that starts with "General"
                    if div_text.startswith("General"):
                        return text, href


    except Exception as e:
        print(f"[!] API fetch failed for {drug_link}: {e}")

    return None


def main():
    print("=== Starting drug dosage scraper ===")

    # Load CSV
    if not os.path.exists(INPUT_FILE):
        print(f"[X] File not found: {INPUT_FILE}")
        return

    df = pd.read_csv(INPUT_FILE)

    if "drug_link" not in df.columns:
        print("[X] Missing 'drug_link' column in CSV.")
        return

    if "drug_dosage_link" not in df.columns:
        df["drug_dosage_link"] = None

    total = len(df)
    print(f"Found {total} entries.")

    for idx, row in df.iterrows():
        drug_link = row["drug_link"]
        existing = row.get("drug_dosage_link")

        if pd.notna(existing) and str(existing).strip():
            # Skip already processed rows
            continue

        print(f"[{idx+1}/{total}] Processing {drug_link} ...")

        result = get_dosage_info_link(drug_link)
        if result:
            text, href = result
            # Ensure full absolute URL
            if href and href.startswith("/"):
                href = f"https://www.drugs.com{href}"
            elif href and not href.startswith("https://"):
                href = f"https://www.drugs.com/{href.lstrip('/')}"

            df.at[idx, "drug_dosage_link"] = href
            print(f"  ✅ Found dosage link: {href}")

        else:
            df.at[idx, "drug_dosage_link"] = None
            print("  ⚠️  No dosage link found.")

        # Save progress after each row to allow resume
        df.to_csv(OUTPUT_FILE, index=False)
        time.sleep(1)  # polite delay to avoid hammering the site

    print("=== Done! ===")


if __name__ == "__main__":
    main()
