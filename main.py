############################################################
#  SUPER SCRAPER — VC DEAL SOURCING ENGINE
#  GitHub + YC + HN + Reddit + Arxiv + LinkedIn + IH + PH + StackOverflow
#  Cleaned, normalized, deduped, sector-tagged
############################################################

import pandas as pd
import requests
import re
import time
from bs4 import BeautifulSoup
import smtplib
from email.mime.text import MIMEText
import os

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By


############################################################
#  BASE DATAFRAME
############################################################

tracker_columns = [
    "Startup", "Founders", "Sector", "Stage", "Source", "Notes"
]
df = pd.DataFrame(columns=tracker_columns)



############################################################
#  NORMALIZATION HELPERS
############################################################

def normalize_deal(deal):
    """Ensure uniform formatting for every scraped row."""
    return {
        "Startup": str(deal.get("Startup", "")).strip(),
        "Founders": str(deal.get("Founders", "")).strip(),
        "Sector": str(deal.get("Sector", "")).strip(),
        "Stage": str(deal.get("Stage", "")).strip(),
        "Source": str(deal.get("Source", "")).strip(),
        "Notes": str(deal.get("Notes", "")).replace("\n", " ").strip()
    }


def add_to_tracker(df, deals):
    """Add a batch of deals in normalized form."""
    for deal in deals:
        df.loc[len(df)] = normalize_deal(deal)
    return df



############################################################
#  GITHUB SCRAPER
############################################################

def get_trending_html():
    url = "https://github.com/trending"
    response = requests.get(url)
    return response.text


def parse_trending(html):
    soup = BeautifulSoup(html, "html.parser")
    repos = soup.find_all("article", class_="Box-row")
    return repos


def extract_repo_data(repos):
    results = []

    for r in repos:
        full_name = r.h2.get_text(strip=True).replace(" ", "").replace("\n", "")
        desc_tag = r.find("p")
        description = desc_tag.get_text(strip=True) if desc_tag else ""
        author = full_name.split("/")[0]

        results.append({
            "Startup": full_name.split("/")[1],
            "Founders": author,
            "Sector": "Developer Tools / AI",
            "Stage": "Prototype",
            "Source": "GitHub Trending",
            "Notes": description
        })

    return results



############################################################
#  YC DIRECTORY SCRAPER (SELENIUM)
############################################################

def scrape_yc_directory():
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--disable-gpu")

    driver = webdriver.Chrome(options=options)
    url = "https://www.ycombinator.com/companies"
    driver.get(url)

    time.sleep(5)

    last_height = driver.execute_script("return document.body.scrollHeight")
    SCROLL_PAUSE = 3
    retries = 0
    MAX_RETRIES = 5

    print("\nScrolling to load all YC companies...")

    while True:
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(SCROLL_PAUSE)
        new_height = driver.execute_script("return document.body.scrollHeight")

        if new_height == last_height:
            retries += 1
            if retries >= MAX_RETRIES:
                break
        else:
            retries = 0

        last_height = new_height

    print("Finished scrolling.")

    company_links = driver.find_elements(By.CSS_SELECTOR, "a[href^='/companies/']")
    print("COMPANY LINKS FOUND:", len(company_links))

    results = []

    for link in company_links:
        try:
            name = link.text.strip()
            if len(name) < 2:
                continue

            results.append({
                "Startup": name,
                "Founders": "Unknown",
                "Sector": "YC Startup",
                "Stage": "Early",
                "Source": "YC Directory",
                "Notes": ""
            })
        except:
            continue

    driver.quit()
    return results



############################################################
#  HACKER NEWS LAUNCH HN SCRAPER
############################################################

def scrape_hackernews_launch():
    url = "https://news.ycombinator.com/show"
    response = requests.get(url)
    soup = BeautifulSoup(response.text, "html.parser")

    results = []

    rows = soup.find_all("tr", class_="athing")
    for row in rows:
        title = row.find("a", class_="storylink")
        if not title:
            continue

        text = title.text.lower()
        if "launch hn" not in text:
            continue

        results.append({
            "Startup": title.text.replace("Launch HN: ", "").strip(),
            "Founders": "Unknown",
            "Sector": "Early HackerNews Startup",
            "Stage": "Pre-Seed",
            "Source": "Hacker News Launch",
            "Notes": title.text
        })

    return results



############################################################
#  REDDIT SCRAPER
############################################################

def scrape_reddit_startups():
    url = "https://www.reddit.com/r/startups/new/"
    headers = {"User-Agent": "Mozilla/5.0"}

    response = requests.get(url, headers=headers)
    soup = BeautifulSoup(response.text, "html.parser")

    results = []
    posts = soup.find_all("h3")

    for post in posts:
        title = post.text.lower()
        if "launch" in title or "built" in title or "startup" in title:
            results.append({
                "Startup": post.text[:50],
                "Founders": "Reddit User",
                "Sector": "Indie/Prototype",
                "Stage": "Idea/Prototype",
                "Source": "Reddit",
                "Notes": post.text
            })

    return results



############################################################
#  ARXIV AI PAPERS SCRAPER
############################################################

def scrape_arxiv_ai():
    url = "https://arxiv.org/list/cs.LG/recent"
    response = requests.get(url)
    soup = BeautifulSoup(response.text, "html.parser")

    results = []

    papers = soup.find_all("dd")
    for paper in papers[:30]:
        title_tag = paper.find("div", class_="list-title mathjax")
        if not title_tag:
            continue

        title = title_tag.text.replace("Title:", "").strip()

        dt = paper.find_previous("dt")
        a_tag = dt.find("a") if dt else None
        href = a_tag.get("href") if (a_tag and a_tag.has_attr("href")) else None
        link = f"https://arxiv.org{href}" if href else "No link available"

        results.append({
            "Startup": title[:50],
            "Founders": "Researchers",
            "Sector": "AI Research / Frontier",
            "Stage": "Pre-Company",
            "Source": "Arxiv AI Papers",
            "Notes": f"{title} | {link}"
        })

    return results



############################################################
#  LINKEDIN STEALTH (GOOGLE SEARCH HACK)
############################################################

def scrape_linkedin_stealth():
    url = "https://www.google.com/search?q=site:linkedin.com/jobs+%22founding+engineer%22"
    headers = {"User-Agent": "Mozilla/5.0"}

    response = requests.get(url, headers=headers)
    soup = BeautifulSoup(response.text, "html.parser")

    results = []

    for div in soup.find_all("div", class_="BNeawe vvjwJb AP7Wnd"):
        title = div.text.strip()
        results.append({
            "Startup": title[:40],
            "Founders": "Unknown",
            "Sector": "Stealth Startup",
            "Stage": "Seed/Stealth",
            "Source": "LinkedIn via Google",
            "Notes": title
        })

    return results



############################################################
#  INDIEHACKERS SCRAPER (STATIC PARTIAL)
############################################################

def scrape_indiehackers():
    url = "https://www.indiehackers.com/products"
    headers = {"User-Agent": "Mozilla/5.0"}
    response = requests.get(url, headers=headers)
    soup = BeautifulSoup(response.text, "html.parser")

    results = []
    titles = soup.find_all("h3")

    for t in titles[:30]:
        name = t.text.strip()
        results.append({
            "Startup": name[:50],
            "Founders": "IH Community",
            "Sector": "Indie SaaS",
            "Stage": "Early",
            "Source": "IndieHackers",
            "Notes": name
        })
    return results



############################################################
#  PRODUCTHUNT RSS SCRAPER
############################################################

def scrape_producthunt():
    url = "https://www.producthunt.com/feed"
    response = requests.get(url)
    soup = BeautifulSoup(response.text, "xml")

    results = []
    items = soup.find_all("item")

    for item in items[:20]:
        title = item.title.text
        desc = item.description.text

        results.append({
            "Startup": title[:50],
            "Founders": "Unknown",
            "Sector": "Product Launch",
            "Stage": "Seed",
            "Source": "ProductHunt",
            "Notes": desc
        })

    return results



############################################################
#  STACKOVERFLOW TOP USERS (DEEP TECH)
############################################################

def scrape_stackoverflow():
    url = "https://stackoverflow.com/tags/python/topusers"
    headers = {"User-Agent": "Mozilla/5.0"}
    response = requests.get(url, headers=headers)
    soup = BeautifulSoup(response.text, "html.parser")

    results = []
    users = soup.find_all("div", class_="user-details")

    for u in users[:20]:
        name = u.find("a").text.strip()
        results.append({
            "Startup": f"{name} (SO User)",
            "Founders": name,
            "Sector": "Deep Tech",
            "Stage": "Pre-startup",
            "Source": "StackOverflow",
            "Notes": "High reputation technical user"
        })
    
    return results



############################################################
#  TWITTER / BUILDING-IN-PUBLIC
############################################################

def scrape_twitter_building_public():
    url = "https://nitter.net/search?f=tweets&q=%22building+in+public%22"
    response = requests.get(url)
    soup = BeautifulSoup(response.text, "html.parser")

    results = []
    tweets = soup.find_all("div", class_="tweet-content media-body")

    for t in tweets[:20]:
        text = t.text.strip()
        results.append({
            "Startup": text[:40],
            "Founders": "Indie/Twitter Builder",
            "Sector": "Early-stage/Indie",
            "Stage": "Prototype",
            "Source": "Twitter Building in Public",
            "Notes": text
        })

    return results



############################################################
# YC CLEANING FUNCTION
############################################################

def clean_yc_notes(text):
    if not text:
        return ("", "", "", "")

    batch_match = re.search(r"(WINTER|SUMMER)\s+\d{4}", text)
    batch = batch_match.group(0) if batch_match else ""

    loc_match = re.search(r"[A-Z][a-zA-Z]+,?\s+[A-Z]{2,}", text)
    location = loc_match.group(0) if loc_match else ""

    sectors = re.findall(r"[A-Z][A-Z ]{3,}", text)
    sector = ", ".join(sectors)

    desc = text.split("\n")[1].strip() if "\n" in text else text

    return (batch, location, sector, desc)



############################################################
# AUTO-SECTOR TAGGING
############################################################

def sector_detect(text, keywords):
    text_lower = text.lower()
    for sector, words in keywords.items():
        for w in words:
            if w in text_lower:
                return sector
    return "Other"

sector_keywords = {
    "AI / Agents": ["ai", "agent", "automation", "llm", "model"],
    "Fintech": ["payment", "finance", "bank", "loan", "credit"],
    "DevTools": ["developer", "api", "cloud", "open source"],
    "SaaS": ["saas", "crm", "analytics", "dashboard"],
    "Marketplace": ["marketplace", "buyer", "seller"],
    "Healthcare": ["health", "bio", "drug"],
    "Logistics": ["logistics", "delivery", "warehouse"],
}
def send_email_alert(new_rows):

    sender = "YOUR_EMAIL@gmail.com"
    password = "YOUR_APP_PASSWORD"
    receiver = "YOUR_EMAIL@gmail.com"

    message = "\n".join(new_rows["Startup"].tolist())

    msg = MIMEText(message)
    msg["Subject"] = "New Startups Detected in VC Scraper"
    msg["From"] = sender
    msg["To"] = receiver

    server = smtplib.SMTP_SSL("smtp.gmail.com", 465)
    server.login(sender, password)
    server.sendmail(sender, receiver, msg.as_string())
    server.quit()


############################################################
# FOUNDER SCORING MODEL
############################################################

def founder_score(row):

    score = 0

    if row["Source"] == "YC Directory":
        score += 10

    if row["Source"] == "GitHub Trending":
        score += 8

    if row["Source"] == "Hacker News Launch":
        score += 6

    if row["Source"] == "ProductHunt":
        score += 5

    if row["Source"] == "Arxiv AI Papers":
        score += 7

    if row["Source"] == "Reddit":
        score += 3

    return score


############################################################
# INVESTMENT THESIS GENERATOR
############################################################

def generate_thesis(df):

    sector_counts = df["AutoSector"].value_counts()
    source_counts = df["Source"].value_counts()

    print("\n------ MARKET INSIGHT ------")
    print("Most active startup sector:", sector_counts.index[0])

    print("\nTop deal sources:")
    print(source_counts.head())


############################################################
#  MAIN FLOW
############################################################

if __name__ == "__main__":

    print("Running full data pipeline...\n")

    # ----------------------
    # SCRAPERS
    # ----------------------

    df = add_to_tracker(df, extract_repo_data(parse_trending(get_trending_html())))
    df = add_to_tracker(df, scrape_yc_directory())
    df = add_to_tracker(df, scrape_hackernews_launch())
    df = add_to_tracker(df, scrape_reddit_startups())
    df = add_to_tracker(df, scrape_arxiv_ai())
    df = add_to_tracker(df, scrape_linkedin_stealth())
    df = add_to_tracker(df, scrape_twitter_building_public())
    df = add_to_tracker(df, scrape_indiehackers())
    df = add_to_tracker(df, scrape_producthunt())
    df = add_to_tracker(df, scrape_stackoverflow())


    ############################################################
    # YC DATA CLEANING
    ############################################################

    df[["Batch", "Location", "YC_Sector", "Clean_Notes"]] = df.apply(
        lambda row: pd.Series(clean_yc_notes(row["Notes"])) if row["Source"] == "YC Directory" else pd.Series(["", "", "", ""]),
        axis=1
    )


    ############################################################
    # AUTO SECTOR TAGGING
    ############################################################

    df["AutoSector"] = df["Notes"].apply(lambda x: sector_detect(x, sector_keywords))


    ############################################################
    # FOUNDER SCORING
    ############################################################

    df["FounderScore"] = df.apply(founder_score, axis=1)


    ############################################################
    # REMOVE DUPLICATES
    ############################################################

    df.drop_duplicates(subset=["Startup", "Source"], inplace=True)
    df.reset_index(drop=True, inplace=True)


    ############################################################
    # EMAIL ALERT SYSTEM
    ############################################################

    previous_file = "previous_tracker.csv"

    if os.path.exists(previous_file):

        old_df = pd.read_csv(previous_file)

        merged = df.merge(old_df, on="Startup", how="left", indicator=True)

        new_rows = merged[merged["_merge"] == "left_only"]

        if len(new_rows) > 0:
            print("New startups detected:", len(new_rows))
            send_email_alert(new_rows)


    ############################################################
    # SAVE FILES
    ############################################################

    df.to_csv("super_tracker.csv", index=False)
    df.to_csv(previous_file, index=False)


    ############################################################
    # INVESTMENT INSIGHTS
    ############################################################

    generate_thesis(df)


    ############################################################
    # FINAL OUTPUT
    ############################################################

    print("\nSUPER TRACKER COMPLETE")
    print("TOTAL DEALS:", len(df))

    print("\nSector Distribution:")
    print(df["AutoSector"].value_counts())

    print("\nTop Scored Startups:")
    print(df.sort_values("FounderScore", ascending=False).head(10)[["Startup","FounderScore","Source"]])