import requests

API_URL = "http://127.0.0.1:8001/tickets"

DEMO_TICKETS = [
    ("Riya Sharma", "ORD-2001", "My order arrived damaged and I want a refund immediately."),
    ("Aman Verma", "ORD-2002", "Where is my order? It was supposed to arrive three days ago."),
    ("Neha Singh", "ORD-2003", "I was charged twice and nobody is helping me. I will take legal action."),
    ("Karan Patel", "ORD-2004", "Please cancel my order, I ordered the wrong size."),
    ("Priya Nair", "ORD-2005", "Thank you so much, the delivery was quick and the product is great!"),
    ("Rahul Mehta", "ORD-2006", "I received the wrong item. I ordered a blue shirt but got a red one."),
    ("Sneha Iyer", "ORD-2007", "How can I return a product I bought two weeks ago?"),
    ("Vikram Rao", "ORD-2008", "My refund has not arrived yet and it has been 10 days. This is unacceptable."),
    ("Anjali Gupta", "ORD-2009", "Can I change the delivery address for my order?"),
    ("Mohit Jain", "ORD-2010", "The product stopped working after two days. I want a replacement."),
    ("Divya Reddy", "ORD-2011", "What is your return policy for electronics?"),
    ("Arjun Das", "ORD-2012", "I am extremely angry. The package is missing and support never replies."),
    ("Kavya Menon", "ORD-2013", "Please track my order and tell me the delivery date."),
    ("Sahil Khan", "ORD-2014", "I want to cancel my order and get my money back right now."),
    ("Pooja Desai", "ORD-2015", "The item I received is different from the photo on the website."),
    ("Rohan Kapoor", "ORD-2016", "Great service! Just wanted to say thanks for the quick refund."),
]

for name, order_id, message in DEMO_TICKETS:
    response = requests.post(
        API_URL,
        json={"customer_name": name, "order_id": order_id, "message": message},
        timeout=90,
    )
    if response.status_code == 200:
        data = response.json()
        print(f"OK  #{data['ticket_id']}  {data['decision']:<13} {name}")
    else:
        print(f"FAILED {name}: {response.status_code} {response.text}")