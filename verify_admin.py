from app import app

client = app.test_client()
response = client.get('/admin')
print('status_code=', response.status_code)
print('has_title=', 'DD Fashions Admin Orders' in response.get_data(as_text=True))
print(response.get_data(as_text=True)[:250])
