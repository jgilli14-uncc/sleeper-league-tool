import requests

BASE_URL = "https://api.sleeper.app/v1"

def get_league(league_id):
    url = f"{BASE_URL}/league/{league_id}"
    return requests.get(url).json()

def get_users(league_id):
    url = f"{BASE_URL}/league/{league_id}/users"
    return requests.get(url).json()

def get_rosters(league_id):
    url = f"{BASE_URL}/league/{league_id}/rosters"
    return requests.get(url).json()

def get_matchups(league_id, week):
    url = f"{BASE_URL}/league/{league_id}/matchups/{week}"
    return requests.get(url).json()
