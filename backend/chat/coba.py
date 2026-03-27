from google import genai

client = genai.Client(api_key="AIzaSyC8whtXe0S_BBmhshO209Kkb_URKLEuC2M")

models = client.models.list()

for m in models:
    print(m.name)