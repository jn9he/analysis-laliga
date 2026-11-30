import time
import pandas as pd
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


def expand_all_matches(driver):
    """
    Locates the 'Show more games' span directly by data-testid and text,
    clicking it via JavaScript to expand all fixtures.
    """
    click_count = 0

    while True:
        try:
            # Scroll to page bottom to trigger DOM rendering of footer elements
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(1)

            # Target the span element directly
            span_elem = WebDriverWait(driver, 4).until(
                EC.presence_of_element_located((
                    By.XPATH, 
                    "//span[@data-testid='wcl-scores-caption-05' and contains(text(), 'Show more games')]"
                ))
            )

            # Scroll element to view
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", span_elem)
            time.sleep(0.5)

            # JS click directly on the span element to trigger event bubbling
            driver.execute_script("arguments[0].click();", span_elem)
            click_count += 1
            print(f"Clicked 'Show more games' span (Click #{click_count})")

            # Pause for AJAX content response and DOM update
            time.sleep(2.5)

        except Exception:
            # Secondary check searching for any span with matching text in case testid varies
            try:
                fallback_span = driver.find_element(By.XPATH, "//span[contains(text(), 'Show more games')]")
                if fallback_span.is_displayed():
                    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", fallback_span)
                    time.sleep(0.5)
                    driver.execute_script("arguments[0].click();", fallback_span)
                    click_count += 1
                    print(f"Clicked via fallback span selector (Click #{click_count})")
                    time.sleep(2.5)
                    continue
            except Exception:
                pass

            print(f"Expansion complete. Total clicks executed: {click_count}")
            break


def parse_match_rows(html_content):
    soup = BeautifulSoup(html_content, "html.parser")
    matches_data = []

    match_rows = soup.find_all("div", attrs={"data-event-row": "true"})

    for match in match_rows:
        try:
            date_elem = match.select_one(".event__stageTime, .wcl-dateContent_eEChT")
            date = date_elem.get_text(strip=True) if date_elem else None

            # Home team details
            home_elem = match.select_one(".event__homeParticipant .wcl-name_jjfMf")
            home_team = home_elem.get_text(strip=True) if home_elem else None

            home_logo_elem = match.select_one(".event__homeParticipant img[data-testid='wcl-participantLogo'], .event__homeParticipant img")
            home_team_logo = (home_logo_elem.get("src") or home_logo_elem.get("data-src")) if home_logo_elem else None

            # Away team details
            away_elem = match.select_one(".event__awayParticipant .wcl-name_jjfMf")
            away_team = away_elem.get_text(strip=True) if away_elem else None

            away_logo_elem = match.select_one(".event__awayParticipant img[data-testid='wcl-participantLogo'], .event__awayParticipant img")
            away_team_logo = (away_logo_elem.get("src") or away_logo_elem.get("data-src")) if away_logo_elem else None

            # Score details
            home_score_elem = match.select_one(".event__score--home")
            away_score_elem = match.select_one(".event__score--away")

            if home_score_elem and away_score_elem:
                score = f"{home_score_elem.get_text(strip=True)} - {away_score_elem.get_text(strip=True)}"
            else:
                score = None

            if home_team and away_team:
                matches_data.append({
                    "date": date,
                    "home_team": home_team,
                    "home_team_logo": home_team_logo,
                    "score": score,
                    "away_team": away_team,
                    "away_team_logo": away_team_logo
                })
        except Exception:
            continue

    return pd.DataFrame(matches_data)


def scrape_soccerway_ui(url):
    options = webdriver.ChromeOptions()
    # options.add_argument("--headless")  # Run without browser window if needed
    driver = webdriver.Chrome(options=options)

    try:
        driver.get(url)
        time.sleep(3)

        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "div[data-event-row='true']"))
        )

        expand_all_matches(driver)

        df = parse_match_rows(driver.page_source)
        return df.drop_duplicates()

    finally:
        driver.quit()


if __name__ == "__main__":
    target_url = "https://us.soccerway.com/spain/laliga-2020-2021/results/"
    results_df = scrape_soccerway_ui(target_url)

    print(f"\nTotal matches extracted: {len(results_df)}")
    print(results_df.head(10))

    results_df.to_csv("laliga_2020_2021_all_matches.csv", index=False)