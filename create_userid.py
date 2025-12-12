from azure.communication.identity import CommunicationIdentityClient

connection_string = "endpoint=https://interview-acs-1.india.communication.azure.com/;accesskey=YOUR_ACCESS_KEY"
client = CommunicationIdentityClient.from_connection_string(connection_string)

user = client.create_user()
print("ACS User ID:", user.properties['id'])

token_response = client.get_token(user, scopes=["voip"])
print("Access token:", token_response.token)
print("Expires on:", token_response.expires_on)

 