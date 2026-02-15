import webbrowser
import urllib.parse
import os
import google.generativeai as genai

# --- Dork Library ---
DORKS = {
    "1": {
        "name": "Login Panels",
        "queries": [
            "site:{target} inurl:login",
            "site:{target} intitle:'login'",
            "site:{target} inurl:admin",
            "site:{target} intext:'username' intext:'password'",
            "site:{target} inurl:wp-login.php"
        ]
    },
    "2": {
        "name": "Exposed Files (PDF, Excel, Conf)",
        "queries": [
            "site:{target} filetype:pdf confidential",
            "site:{target} filetype:xlsx 'salary' OR 'finance'",
            "site:{target} filetype:env",
            "site:{target} filetype:sql",
            "site:{target} filetype:log"
        ]
    },
    "3": {
        "name": "Config & Backup Files",
        "queries": [
            "site:{target} inurl:config",
            "site:{target} intitle:'index of' backup",
            "site:{target} inurl:.git",
            "site:{target} inurl:.vscode",
            "site:{target} filetype:ini"
        ]
    },
    "5": {
        "name": "PDF Deep Check (Sensitive Docs)",
        "queries": [
            "site:{target} filetype:pdf confidential",
            "site:{target} filetype:pdf 'internal use only'",
            "site:{target} filetype:pdf 'not for public release'",
            "site:{target} filetype:pdf 'classified'",
            "site:{target} filetype:pdf 'salary' OR 'payroll'",
            "site:{target} filetype:pdf 'invoice' OR 'billing'"
        ]
    },
    "6": {
        "name": "Databases & SQL",
        "queries": [
            "site:{target} inurl:/phpmyadmin/index.php",
            "site:{target} filetype:sql 'INSERT INTO'",
            "site:{target} 'index of' 'db.sql'"
        ]
    },
    "7": {
        "name": "API Keys & Secrets",
        "queries": [
            "site:{target} filetype:env",
            "site:{target} filetype:json 'firebase'",
            "site:{target} 'apiKey'"
        ]
    },
    "8": {
        "name": "Cloud Infra (S3/Azure)",
        "queries": [
            "site:s3.amazonaws.com {target}",
            "site:blob.core.windows.net {target}"
        ]
    },
    "9": {
        "name": "Social & Public Boards",
        "queries": [
            "site:trello.com {target}",
            "site:jira.atlassian.com {target}",
            "site:docs.google.com/spreadsheets {target}"
        ]
    },
    "10": {
        "name": "Infrastructure & Admin",
        "queries": [
            "site:{target} inurl:server-status",
            "site:{target} inurl:phpinfo.php",
            "site:{target} inurl:8080"
        ]
    }
}

def clear_screen():
    os.system('cls' if os.name == 'nt' else 'clear')

def get_gemini_dorks(target, model):
    print(f"\n[AI] Asking Gemini to generate custom dorks for {target}...")
    prompt = f"Act as an ethical hacker. Generate 5 unique and advanced Google Dork queries for the domain '{target}'. Focus on finding sensitive files, login portals, or infrastructure details. Output ONLY the queries, one per line, no numbering or extra text."
    
    try:
        response = model.generate_content(prompt)
        return response.text.strip().split('\n')
    except Exception as e:
        print(f"Error with Gemini API: {e}")
        return []

def main():
    clear_screen()
    print("================================")
    print("   DORK-HUNTER (OSINT TOOL)    ")
    print("================================\n")

    target = input("Enter target domain (e.g., example.com): ").strip()
    if not target:
        print("Target cannot be empty!")
        return

    # Gemini Setup
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        api_key = input("Enter your Gemini API Key (or press Enter to skip AI features): ").strip()
    
    model = None
    if api_key:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel('gemini-1.5-flash')

    print("\nSelect Category:")
    for key, val in DORKS.items():
        print(f"{key}. {val['name']}")
    print("11. Ask Gemini (AI Custom)")
    print("12. Run EVERYTHING")

    choice = input("\nChoice (1-12): ").strip()

    final_queries = []

    if choice in DORKS:
        final_queries = [q.format(target=target) for q in DORKS[choice]['queries']]
    elif choice == "11":
        if model:
            final_queries = get_gemini_dorks(target, model)
        else:
            print("Gemini API Key required for this feature!")
            return
    elif choice == "12":
        for cat in DORKS.values():
            final_queries.extend([q.format(target=target) for q in cat['queries']])
        if model:
            final_queries.extend(get_gemini_dorks(target, model))
    else:
        print("Invalid choice!")
        return

    if not final_queries:
        print("No dorks generated.")
        return

    print(f"\n[+] Generated {len(final_queries)} dorks.")
    
    save_choice = input("Save results to dork_results.txt? (y/n): ").lower()
    if save_choice == 'y':
        with open("dork_results.txt", "w") as f:
            for q in final_queries:
                f.write(q + "\n")
        print("[*] Saved to dork_results.txt")

    open_choice = input("Open all queries in browser tabs? (y/n): ").lower()
    if open_choice == 'y':
        print("[*] Opening browser tabs... Be careful if there are many!")
        for q in final_queries:
            encoded_query = urllib.parse.quote(q)
            url = f"https://www.google.com/search?q={encoded_query}"
            webbrowser.open(url)

    print("\nDone. Happy Hunting!")

if __name__ == "__main__":
    main()
