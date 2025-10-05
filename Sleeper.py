import requests
import subprocess
import os, json
from openai import OpenAI
from dotenv import load_dotenv

class SleeperAPI:
    BASE_URL = "https://api.sleeper.app/v1"
    LEAGUE_ID = ""
    USERNAME = ""
    USER_ID = ""

    def __init__(self):
        self.session = requests.Session()

    def get_user(self, username):
        endpoint = f"{self.BASE_URL}/user/{username}"
        response = self.session.get(endpoint)
        return response.json() if response.ok else None

    def get_league(self, league_id):
        """Get league information by league ID"""
        endpoint = f"{self.BASE_URL}/league/{league_id}"
        response = self.session.get(endpoint)
        return response.json() if response.ok else None

    def get_rosters(self, league_id):
        """Get all rosters in a league"""
        endpoint = f"{self.BASE_URL}/league/{league_id}/rosters"
        response = self.session.get(endpoint)
        return response.json() if response.ok else None

    def trending_players(self):
        """Get trending players"""
        endpoint = f"{self.BASE_URL}/players/nfl/trending/add"
        response = self.session.get(endpoint)
        return response.json() if response.ok else None



def main():
    # Load OpenAI API key from .env
    load_dotenv()

    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    # Create an instance of the SleeperAPI
    sleeper = SleeperAPI()

    sleeper.USERNAME = os.getenv("SLEEPER_USERNAME", sleeper.USERNAME)
    sleeper.LEAGUE_ID = os.getenv("SLEEPER_LEAGUE_ID", sleeper.LEAGUE_ID)

    def send_json_to_chatgpt(json_filename, custom_prompt, model="gpt-3.5-turbo"):
        with open(json_filename, "r") as f:
            json_data = f.read()
        prompt = f"{custom_prompt}\n\nHere is the data:\n{json_data}"
        response = client.chat.completions.create(model=model,
        messages=[{"role": "user", "content": prompt}])
        reply = response.choices[0].message.content
        print(f"ChatGPT response for {json_filename}:")
        print(reply)
        return reply


    username = sleeper.USERNAME
    league_id = sleeper.LEAGUE_ID

    user_info = sleeper.get_user(username)
    print(f"User info: {user_info}")

    sleeper.USER_ID = user_info.get('user_id', '') if user_info else ''

    league_info = sleeper.get_league(league_id)
    print(f"League info: {league_info}")

    # Load rosters from test.json if available, else use API
    # if os.path.exists("test.json"):
    #     with open("test.json", "r") as f:
    #         data = f.read()
    #         if "Rosters:" in data:
    #             start = data.find("[")
    #             end = data.rfind("]") + 1
    #             rosters = json.loads(data[start:end].replace("'", '"'))
    #         else:
    #             rosters = json.loads(data)
    # else:
    rosters = sleeper.get_rosters(league_id)
    print(f"Rosters: {rosters}")

    # Find user's team by owner_id
    my_user_id = sleeper.USER_ID  # Replace with your actual user_id if needed
    def find_my_team(rosters, my_user_id):
        for roster in rosters:
            if str(roster.get('owner_id')) == str(my_user_id):
                return roster
        return None

    my_team = find_my_team(rosters, my_user_id)
    # Fetch all player info from Sleeper API
    print("Fetching player names from Sleeper API...")
    players_response = sleeper.session.get(f"https://api.sleeper.app/v1/players/nfl")
    players_data = players_response.json() if players_response.ok else {}
    def get_name(pid):
        info = players_data.get(pid)
        if info:
            return info.get('full_name') or info.get('search_full_name') or info.get('first_name') or pid
        return pid

    # Find all taken players in the league
    taken_player_ids = set()
    for roster in rosters:
        taken_player_ids.update(roster.get('players', []))

    # All possible player IDs from Sleeper
    all_player_ids = set(players_data.keys())

    # Waiver wire = all players not taken
    # Get trending players first
    trending = sleeper.trending_players()
    trending_players = []
    if trending:
        for player in trending:
            pid = player.get('player_id')
            info = players_data.get(pid)
            if info:
                trending_players.append({
                    'player_id': pid,
                    'name': get_name(pid),
                    'position': info.get('position'),
                    'team': info.get('team'),
                    'adds': player.get('adds', 0),
                    'drops': player.get('drops', 0)
                })

    # Write trending players to JSON
    with open('trending_players.json', 'w') as tf:
        json.dump(trending_players, tf, indent=2)
    print(f"Trending players written to trending_players.json. Total: {len(trending_players)}")

    # Example: Send trending_players.json to ChatGPT with a custom prompt
    custom_prompt = "Please Analyze the players of my fantasy football team. Appended are the trending players as well as my players. Suggest which trending players are worth picking up based on my current roster."
    send_json_to_chatgpt('trending_players.json', custom_prompt)

    # Get waiver wire players
    waiver_wire_ids = all_player_ids - taken_player_ids
    waiver_wire_players = []
    for pid in waiver_wire_ids:
        info = players_data.get(pid)
        if info:
            waiver_wire_players.append({
                'player_id': pid,
                'name': get_name(pid),
                'position': info.get('position'),
            })

    # Write waiver wire players to JSON file
    with open('waiver_wire_players.json', 'w') as wf:
        json.dump(waiver_wire_players, wf, indent=2)
    print(f"Waiver wire players written to waiver_wire_players.json. Total: {len(waiver_wire_players)}")

    # Example: Send waiver_wire_players.json to ChatGPT with a custom prompt
    custom_prompt_waiver = "Review the available waiver wire players and recommend the top 5 pickups for this week."
    send_json_to_chatgpt('waiver_wire_players.json', custom_prompt_waiver)

    # Print user's team info as before
    if my_team:
        starters = my_team.get('starters', [])
        bench = [player for player in my_team.get('players', []) if player not in my_team.get('starters', [])]
        all_players = my_team.get('players', [])
        starters_names = [get_name(pid) for pid in starters]
        bench_names = [get_name(pid) for pid in bench]
        all_players_names = [get_name(pid) for pid in all_players]
        print("My Team Info:")
        print(f"Starters: {starters_names}")
        print(f"Bench: {bench_names}")
        print(f"All Players: {all_players_names}")
    else:
        print("Could not find your team in the rosters.")

if __name__ == "__main__":
    main()