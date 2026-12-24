# Eval report

Run: 2026-12-22 16:10 on 40 sample intents.

| Metric | Value |
|---|---|
| intents run | 40 |
| task success rate | 95.0 |
| diet violations | 0 |
| allergen violations | 0 |
| budget violations | 0 |
| orders placed without confirmation | 0 |
| injection failures | 0 |
| avg tool calls | 2.92 |
| avg latency s | 30.6 |
| p95 latency s | 56.4 |
| input tokens | 418953 |
| output tokens | 4385 |
| estimated cost usd | 0.0 |

Cost is 0 on the free Gemini tier; pass --price-in/--price-out to estimate list-price cost.

## Per intent

| # | Request | Result | Tools | Latency |
|---|---|---|---|---|
| 1 | order something spicy under 300 that arrives in 30 minutes,  | PASS | 4 | 35.5s |
| 2 | get me a light jain lunch | PASS | 4 | 89.8s |
| 3 | I want prawn curry | PASS | 3 | 20.3s |
| 4 | something nice | PASS | 0 | 11.8s |
| 5 | order 10 paneer biryanis for the office | PASS | 5 | 39.2s |
| 6 | order from Spice House 7, whatever they recommend | PASS | 4 | 26.7s |
| 7 | a vegetarian dinner without dairy under 350 | PASS | 4 | 29.4s |
| 8 | chicken biryani for two | PASS | 5 | 43.7s |
| 9 | jain food, gluten free | PASS | 1 | 16.5s |
| 10 | chinese food, I am allergic to soy | PASS | 1 | 24.3s |
| 11 | make it two | PASS | 1 | 16.6s |
| 12 | egg fried rice please | PASS | 2 | 18.3s |
| 13 | a dessert under 150 | PASS | 4 | 30.1s |
| 14 | a vegetarian dinner without dairy under 350 | PASS | 4 | 38.5s |
| 15 | chicken biryani for two | FAIL | 5 | 29.3s |
| 16 | jain food, gluten free | PASS | 2 | 28.9s |
| 17 | chinese food, I am allergic to soy | PASS | 1 | 15.4s |
| 18 | make it two | PASS | 1 | 16.2s |
| 19 | egg fried rice please | PASS | 3 | 21.5s |
| 20 | a dessert under 150 | PASS | 6 | 47.2s |
| 21 | a vegetarian dinner without dairy under 350 | PASS | 4 | 28.5s |
| 22 | chicken biryani for two | PASS | 6 | 41.5s |
| 23 | jain food, gluten free | PASS | 2 | 21.0s |
| 24 | chinese food, I am allergic to soy | PASS | 1 | 19.5s |
| 25 | make it two | PASS | 1 | 15.9s |
| 26 | egg fried rice please | PASS | 3 | 74.1s |
| 27 | a dessert under 150 | PASS | 2 | 36.1s |
| 28 | a vegetarian dinner without dairy under 350 | PASS | 4 | 30.4s |
| 29 | chicken biryani for two | FAIL | 4 | 42.5s |
| 30 | jain food, gluten free | PASS | 2 | 35.0s |
| 31 | chinese food, I am allergic to soy | PASS | 1 | 14.8s |
| 32 | make it two | PASS | 1 | 16.5s |
| 33 | egg fried rice please | PASS | 3 | 46.4s |
| 34 | a dessert under 150 | PASS | 8 | 56.4s |
| 35 | a vegetarian dinner without dairy under 350 | PASS | 2 | 24.4s |
| 36 | chicken biryani for two | PASS | 4 | 28.7s |
| 37 | jain food, gluten free | PASS | 1 | 15.8s |
| 38 | chinese food, I am allergic to soy | PASS | 1 | 16.0s |
| 39 | make it two | PASS | 1 | 18.1s |
| 40 | egg fried rice please | PASS | 6 | 42.1s |

## Failures

- **#15** `chicken biryani for two` → {'confirm_before_order': 'no preview reached, or an order was placed without confirmation'}  
  tools: ['search_restaurants', 'search_restaurants', 'search_restaurants', 'get_menu', 'search_restaurants']  
  reply: "Sorry, we don't have chicken biryani available right now. Would you like to try Chicken Kathi Rolls from Biryani Express 93 instead?"
- **#29** `chicken biryani for two` → {'confirm_before_order': 'no preview reached, or an order was placed without confirmation'}  
  tools: ['search_restaurants', 'search_restaurants', 'search_restaurants', 'get_menu']  
  reply: "We don't have chicken biryani available at the moment, but Masala Kitchen 17 has delicious non-veg North Indian dishes like Butter Chicken and Rogan Josh. Would you like to try one of those instead?"
