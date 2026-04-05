import streamlit as st
import requests
import openai
from datetime import datetime
import pandas as pd

# Define the Streamlit app configuration
st.set_page_config(page_title="Git Commit Story Generator", page_icon="📖")

st.title("Git Commit Story Generator ")
st.write("Enter a GitHub username to generate a narrative story about their coding journey based on their recent public commits!")

# Get GitHub username from user input
username = st.text_input("GitHub Username", placeholder="e.g., torvalds")

if st.button("Generate My Story"):
    if not username:
        st.warning("Please enter a username.")
    else:
        with st.spinner("Fetching data and writing story..."):
            # Load OpenAI API key from Streamlit secrets
            try:
                api_key = st.secrets["OPENAI_API_KEY"]
                client = openai.OpenAI(api_key=api_key)
            except KeyError:
                st.error("OpenAI API key not found. Please set OPENAI_API_KEY in .streamlit/secrets.toml")
                st.stop()
            
            # 1. Fetch public repos
            repos_url = f"https://api.github.com/users/{username}/repos?per_page=10&sort=updated"
            response = requests.get(repos_url)
            
            if response.status_code == 404:
                st.error(f"GitHub user '{username}' could not be found.")
                st.stop()
            elif response.status_code != 200:
                st.error(f"Error fetching repositories: {response.status_code}")
                st.stop()
                
            repos = response.json()
            
            # Limit to top 5 repos as per requirements
            repos = repos[:5]
            
            all_commits = []
            
            # 2. Fetch commits for each repo
            for repo in repos:
                repo_name = repo['name']
                commits_url = f"https://api.github.com/repos/{username}/{repo_name}/commits?per_page=10"
                commits_response = requests.get(commits_url)
                
                # If error or no commits, skip silently as requested
                if commits_response.status_code == 200:
                    commits_data = commits_response.json()
                    
                    # Ensure it's a list (just in case of api quirks)
                    if isinstance(commits_data, list):
                        for commit_obj in commits_data:
                            try:
                                # Extract required information
                                commit_message = commit_obj['commit']['message']
                                commit_date_str = commit_obj['commit']['author']['date']
                                # Parse date so we can sort chronologically later
                                commit_date = datetime.strptime(commit_date_str, "%Y-%m-%dT%H:%M:%SZ")
                                
                                all_commits.append({
                                    "Repository": repo_name,
                                    "Date": commit_date,
                                    "Message": commit_message
                                })
                            except (KeyError, TypeError):
                                # Skip over unexpected malformed objects silently
                                continue
            
            if not all_commits:
                st.warning(f"No commits found for user {username} in their most recently updated repos.")
                st.stop()
                
            # 3. Sort commits by date (ascending, so oldest to newest for the narrative)
            all_commits.sort(key=lambda x: x["Date"])
            
            # Format commits so GPT can read them
            commits_text = "\n".join(
                [f"- Repo: {c['Repository']} | Date: {c['Date'].strftime('%Y-%m-%d')} | Message: {c['Message']}" for c in all_commits]
            )
            
            system_prompt = (
                "You are a creative writer. Given a list of GitHub commits from a "
                "developer, write a 3-paragraph narrative story about their coding "
                "journey. Mention specific projects and commit messages naturally. "
                "Make it engaging, human, and slightly dramatic. Address the developer "
                "in second person."
            )
            
            # 4. Generate story by calling OpenAI API
            try:
                chat_completion = client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": f"Here are the commits:\n{commits_text}"}
                    ]
                )
                story = chat_completion.choices[0].message.content
                
                # 5. Display the final story
                st.success("Your story is ready!")
                st.info(story)  # Using st.info for a styled text box as an alternative, or st.markdown
                
                st.divider()
                
                # 6. Below the story, display a small dataframe table of the commits
                st.subheader("Commits Used for the Story")
                
                # Convert dates back to string for the dataframe visualization
                for c in all_commits:
                    c["Date"] = c["Date"].strftime('%Y-%m-%d %H:%M:%S')
                    
                df = pd.DataFrame(all_commits)
                st.dataframe(df, use_container_width=True)
                
            except Exception as e:
                # If OpenAI call fails, show the error message
                st.error(f"Error calling OpenAI API: {str(e)}")
