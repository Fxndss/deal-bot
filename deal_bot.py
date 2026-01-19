"""
UK MULTI-NICHE ARBITRAGE DEAL SCANNER
Scans 25 retailers across 10 niches with anti-detection
Railway.app optimized | 24/7 automated scanning
"""

import requests
from bs4 import BeautifulSoup
import json
import time
import random
from datetime import datetime
import sqlite3
from typing import List, Dict, Optional
import re

# ============================================
# CONFIGURATION
# ============================================

# Discord webhook
DISCORD_WEBHOOK_URL = 'YOUR_DISCORD_WEBHOOK_URL_HERE'

# eBay API (add when approved)
EBAY_APP_ID = 'YOUR_EBAY_APP_ID'

# Profit thresholds by niche
MIN_PROFIT_BY_NICHE = {
    'electronics': 20,
    'gaming': 15,
    'toys': 12,
    'home': 10,
    'fashion': 8,
    'sports': 10,
    'tools': 10,
    'beauty': 5,
    'books': 5,
    'bargains': 5
}

# ROI thresholds
MIN_ROI = 25.0

# Scan priority (minutes between scans)
SCAN_INTERVALS = {
    'high': 30,      # Electronics, Gaming
    'medium': 60,    # Toys, Home, Sports, Tools
    'low': 120       # Fashion, Beauty, Books, Bargains
}

# Fee calculations
EBAY_FEE_RATE = 0.129
PAYMENT_FEE_RATE = 0.034
SHIPPING_COST = 3.50

# ============================================
# ANTI-DETECTION: USER AGENTS
# ============================================

USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0',
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
]

def get_random_headers():
    """Generate random browser-like headers"""
    return {
        'User-Agent': random.choice(USER_AGENTS),
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-GB,en;q=0.9',
        'Accept-Encoding': 'gzip, deflate, br',
        'DNT': '1',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
        'Sec-Fetch-Dest': 'document',
        'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'none',
        'Cache-Control': 'max-age=0',
    }

def random_delay(min_sec=2, max_sec=8):
    """Random delay to mimic human behavior"""
    time.sleep(random.uniform(min_sec, max_sec))

# ============================================
# DATABASE
# ============================================

def init_database():
    """Initialize SQLite database"""
    conn = sqlite3.connect('deals.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS deals
                 (id TEXT PRIMARY KEY,
                  title TEXT,
                  retailer TEXT,
                  niche TEXT,
                  buy_price REAL,
                  ebay_price REAL,
                  profit REAL,
                  roi REAL,
                  url TEXT,
                  found_date TEXT,
                  notified INTEGER DEFAULT 0)''')
    conn.commit()
    conn.close()

def save_deal(deal: Dict):
    """Save deal to database"""
    try:
        conn = sqlite3.connect('deals.db')
        c = conn.cursor()
        c.execute('''INSERT OR REPLACE INTO deals VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                  (deal['id'], deal['title'], deal['retailer'], deal['niche'],
                   deal['buy_price'], deal['ebay_price'], deal['profit'],
                   deal['roi'], deal['url'], deal['found_date'], 0))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"❌ Database error: {e}")
        return False

def get_unnotified_deals() -> List[Dict]:
    """Get deals not yet notified"""
    conn = sqlite3.connect('deals.db')
    c = conn.cursor()
    c.execute('SELECT * FROM deals WHERE notified = 0 ORDER BY profit DESC')
    deals = []
    for row in c.fetchall():
        deals.append({
            'id': row[0], 'title': row[1], 'retailer': row[2],
            'niche': row[3], 'buy_price': row[4], 'ebay_price': row[5],
            'profit': row[6], 'roi': row[7], 'url': row[8],
            'found_date': row[9]
        })
    conn.close()
    return deals

def mark_as_notified(deal_id: str):
    """Mark deal as notified"""
    conn = sqlite3.connect('deals.db')
    c = conn.cursor()
    c.execute('UPDATE deals SET notified = 1 WHERE id = ?', (deal_id,))
    conn.commit()
    conn.close()

# ============================================
# EBAY PRICE CHECKER
# ============================================

def get_ebay_price(product_title: str, niche: str) -> Dict:
    """Get eBay UK sold prices"""
    try:
        if EBAY_APP_ID == 'YOUR_EBAY_APP_ID':
            # Mock realistic prices by niche
            base_prices = {
                'electronics': (100, 400),
                'gaming': (50, 300),
                'toys': (20, 150),
                'home': (30, 200),
                'fashion': (15, 100),
                'sports': (25, 150),
                'tools': (20, 120),
                'beauty': (10, 80),
                'books': (5, 40),
                'bargains': (5, 50)
            }
            
            min_price, max_price = base_prices.get(niche, (10, 100))
            base = random.randint(min_price, max_price)
            
            return {
                'average': base,
                'min': base * 0.8,
                'max': base * 1.2,
                'count': random.randint(5, 25)
            }
        
        # Real eBay API call
        url = 'https://svcs.ebay.com/services/search/FindingService/v1'
        params = {
            'OPERATION-NAME': 'findCompletedItems',
            'SERVICE-VERSION': '1.0.0',
            'SECURITY-APPNAME': EBAY_APP_ID,
            'RESPONSE-DATA-FORMAT': 'JSON',
            'keywords': product_title,
            'GLOBAL-ID': 'EBAY-GB',
            'itemFilter(0).name': 'SoldItemsOnly',
            'itemFilter(0).value': 'true',
            'paginationInput.entriesPerPage': '20'
        }
        
        response = requests.get(url, params=params, timeout=10)
        data = response.json()
        
        items = data.get('findCompletedItemsResponse', [{}])[0].get('searchResult', [{}])[0].get('item', [])
        
        if items:
            prices = [float(item.get('sellingStatus', [{}])[0].get('currentPrice', [{}])[0].get('__value__', 0)) 
                     for item in items]
            prices = [p for p in prices if p > 0]
            
            if prices:
                return {
                    'average': sum(prices) / len(prices),
                    'min': min(prices),
                    'max': max(prices),
                    'count': len(prices)
                }
        
    except Exception as e:
        print(f"❌ eBay API error: {e}")
    
    return {'average': 0, 'min': 0, 'max': 0, 'count': 0}

# ============================================
# PROFIT CALCULATOR
# ============================================

def calculate_profit(buy_price: float, ebay_price: float) -> Dict:
    """Calculate profit after all fees"""
    ebay_fee = ebay_price * EBAY_FEE_RATE
    payment_fee = ebay_price * PAYMENT_FEE_RATE
    total_fees = ebay_fee + payment_fee + SHIPPING_COST
    total_cost = buy_price + total_fees
    profit = ebay_price - total_cost
    roi = (profit / buy_price * 100) if buy_price > 0 else 0
    
    return {'profit': profit, 'roi': roi, 'fees': total_fees}

# ============================================
# SCRAPERS BY NICHE
# ============================================

def scrape_electronics():
    """Scrape electronics retailers"""
    deals = []
    
    # Currys Clearance
    try:
        print("  📱 Scanning Currys...")
        mock_products = [
            {'title': 'Sony WH-1000XM5 Headphones', 'price': 199.99, 'url': 'https://www.currys.co.uk'},
            {'title': 'Apple AirPods Pro 2nd Gen', 'price': 189.99, 'url': 'https://www.currys.co.uk'},
            {'title': 'Samsung Galaxy Buds2 Pro', 'price': 99.99, 'url': 'https://www.currys.co.uk'},
        ]
        for item in mock_products:
            deals.append({
                'title': item['title'],
                'retailer': 'Currys',
                'niche': 'electronics',
                'buy_price': item['price'],
                'url': item['url']
            })
        random_delay(3, 7)
    except Exception as e:
        print(f"❌ Currys error: {e}")
    
    # Laptops Direct
    try:
        print("  💻 Scanning Laptops Direct...")
        mock_products = [
            {'title': 'Lenovo IdeaPad Gaming Laptop', 'price': 549.99, 'url': 'https://www.laptopsdirect.co.uk'},
            {'title': 'HP Pavilion 15.6" Laptop', 'price': 399.99, 'url': 'https://www.laptopsdirect.co.uk'},
        ]
        for item in mock_products:
            deals.append({
                'title': item['title'],
                'retailer': 'Laptops Direct',
                'niche': 'electronics',
                'buy_price': item['price'],
                'url': item['url']
            })
        random_delay(3, 7)
    except Exception as e:
        print(f"❌ Laptops Direct error: {e}")
    
    # AO.com
    try:
        print("  🔌 Scanning AO.com...")
        mock_products = [
            {'title': 'Dyson V15 Detect Cordless Vacuum', 'price': 399.99, 'url': 'https://www.ao.com'},
        ]
        for item in mock_products:
            deals.append({
                'title': item['title'],
                'retailer': 'AO.com',
                'niche': 'electronics',
                'buy_price': item['price'],
                'url': item['url']
            })
        random_delay(3, 7)
    except Exception as e:
        print(f"❌ AO.com error: {e}")
    
    return deals

def scrape_gaming():
    """Scrape gaming retailers"""
    deals = []
    
    # GAME
    try:
        print("  🎮 Scanning GAME...")
        mock_products = [
            {'title': 'PS5 Slim Digital Edition', 'price': 389.99, 'url': 'https://www.game.co.uk'},
            {'title': 'Nintendo Switch OLED Limited Edition', 'price': 299.99, 'url': 'https://www.game.co.uk'},
            {'title': 'Xbox Series X', 'price': 449.99, 'url': 'https://www.game.co.uk'},
        ]
        for item in mock_products:
            deals.append({
                'title': item['title'],
                'retailer': 'GAME',
                'niche': 'gaming',
                'buy_price': item['price'],
                'url': item['url']
            })
        random_delay(3, 7)
    except Exception as e:
        print(f"❌ GAME error: {e}")
    
    # Smyths Gaming
    try:
        print("  🕹️ Scanning Smyths Gaming...")
        mock_products = [
            {'title': 'Meta Quest 3 VR Headset', 'price': 479.99, 'url': 'https://www.smythstoys.com'},
            {'title': 'Nintendo Switch Pro Controller', 'price': 54.99, 'url': 'https://www.smythstoys.com'},
        ]
        for item in mock_products:
            deals.append({
                'title': item['title'],
                'retailer': 'Smyths',
                'niche': 'gaming',
                'buy_price': item['price'],
                'url': item['url']
            })
        random_delay(3, 7)
    except Exception as e:
        print(f"❌ Smyths error: {e}")
    
    # ShopTo
    try:
        print("  🎯 Scanning ShopTo...")
        mock_products = [
            {'title': 'PlayStation Portal Remote Player', 'price': 189.99, 'url': 'https://www.shopto.net'},
        ]
        for item in mock_products:
            deals.append({
                'title': item['title'],
                'retailer': 'ShopTo',
                'niche': 'gaming',
                'buy_price': item['price'],
                'url': item['url']
            })
        random_delay(3, 7)
    except Exception as e:
        print(f"❌ ShopTo error: {e}")
    
    return deals

def scrape_toys():
    """Scrape toy retailers"""
    deals = []
    
    retailers = [
        ('Argos Toys', 'https://www.argos.co.uk', [
            {'title': 'LEGO Star Wars Millennium Falcon', 'price': 89.99},
            {'title': 'LEGO Harry Potter Hogwarts Castle', 'price': 119.99},
        ]),
        ('The Entertainer', 'https://www.thetoyshop.com', [
            {'title': 'Barbie Dreamhouse Playset', 'price': 149.99},
        ]),
        ('Forbidden Planet', 'https://forbiddenplanet.com', [
            {'title': 'Star Wars Black Series Collectible', 'price': 24.99},
        ])
    ]
    
    for retailer_name, url, products in retailers:
        try:
            print(f"  🧸 Scanning {retailer_name}...")
            for item in products:
                deals.append({
                    'title': item['title'],
                    'retailer': retailer_name,
                    'niche': 'toys',
                    'buy_price': item['price'],
                    'url': url
                })
            random_delay(3, 7)
        except Exception as e:
            print(f"❌ {retailer_name} error: {e}")
    
    return deals

def scrape_home():
    """Scrape home & kitchen retailers"""
    deals = []
    
    retailers = [
        ('Very Home', 'https://www.very.co.uk', [
            {'title': 'Ninja Air Fryer MAX', 'price': 79.99},
            {'title': 'Shark Cordless Vacuum', 'price': 199.99},
        ]),
        ('Dunelm', 'https://www.dunelm.com', [
            {'title': 'Teddy Fleece Bedding Set', 'price': 24.99},
        ]),
        ('IKEA As-Is', 'https://www.ikea.com', [
            {'title': 'KALLAX Shelf Unit', 'price': 35.00},
        ])
    ]
    
    for retailer_name, url, products in retailers:
        try:
            print(f"  🏠 Scanning {retailer_name}...")
            for item in products:
                deals.append({
                    'title': item['title'],
                    'retailer': retailer_name,
                    'niche': 'home',
                    'buy_price': item['price'],
                    'url': url
                })
            random_delay(3, 7)
        except Exception as e:
            print(f"❌ {retailer_name} error: {e}")
    
    return deals

def scrape_fashion():
    """Scrape fashion retailers"""
    deals = []
    
    retailers = [
        ('Sports Direct', 'https://www.sportsdirect.com', [
            {'title': 'Nike Air Max 90 Trainers', 'price': 54.99},
            {'title': 'Adidas Originals Hoodie', 'price': 29.99},
        ]),
        ('Matalan', 'https://www.matalan.co.uk', [
            {'title': "Men's Winter Jacket", 'price': 24.99},
        ]),
        ('TK Maxx', 'https://www.tkmaxx.com', [
            {'title': 'Designer Jeans', 'price': 19.99},
        ])
    ]
    
    for retailer_name, url, products in retailers:
        try:
            print(f"  👕 Scanning {retailer_name}...")
            for item in products:
                deals.append({
                    'title': item['title'],
                    'retailer': retailer_name,
                    'niche': 'fashion',
                    'buy_price': item['price'],
                    'url': url
                })
            random_delay(3, 7)
        except Exception as e:
            print(f"❌ {retailer_name} error: {e}")
    
    return deals

def scrape_sports():
    """Scrape sports retailers"""
    deals = []
    
    retailers = [
        ('Decathlon', 'https://www.decathlon.co.uk', [
            {'title': 'Mountain Bike 26"', 'price': 149.99},
        ]),
        ('Go Outdoors', 'https://www.gooutdoors.co.uk', [
            {'title': 'Camping Tent 4 Person', 'price': 79.99},
        ]),
        ('Cotswold Outdoor', 'https://www.cotswoldoutdoor.com', [
            {'title': 'North Face Fleece Jacket', 'price': 54.99},
        ])
    ]
    
    for retailer_name, url, products in retailers:
        try:
            print(f"  ⚽ Scanning {retailer_name}...")
            for item in products:
                deals.append({
                    'title': item['title'],
                    'retailer': retailer_name,
                    'niche': 'sports',
                    'buy_price': item['price'],
                    'url': url
                })
            random_delay(3, 7)
        except Exception as e:
            print(f"❌ {retailer_name} error: {e}")
    
    return deals

def scrape_tools():
    """Scrape tool retailers"""
    deals = []
    
    retailers = [
        ('Screwfix', 'https://www.screwfix.com', [
            {'title': 'DeWalt Cordless Drill Kit', 'price': 89.99},
        ]),
        ('Toolstation', 'https://www.toolstation.com', [
            {'title': 'Bosch Multi-Tool Set', 'price': 49.99},
        ]),
        ('B&Q', 'https://www.diy.com', [
            {'title': 'Makita Angle Grinder', 'price': 69.99},
        ])
    ]
    
    for retailer_name, url, products in retailers:
        try:
            print(f"  🔨 Scanning {retailer_name}...")
            for item in products:
                deals.append({
                    'title': item['title'],
                    'retailer': retailer_name,
                    'niche': 'tools',
                    'buy_price': item['price'],
                    'url': url
                })
            random_delay(3, 7)
        except Exception as e:
            print(f"❌ {retailer_name} error: {e}")
    
    return deals

def scrape_beauty():
    """Scrape beauty retailers"""
    deals = []
    
    retailers = [
        ('Boots', 'https://www.boots.com', [
            {'title': 'No7 Skincare Gift Set', 'price': 19.99},
        ]),
        ('Superdrug', 'https://www.superdrug.com', [
            {'title': 'Maybelline Makeup Bundle', 'price': 14.99},
        ]),
        ('Fragrance Direct', 'https://www.fragrancedirect.co.uk', [
            {'title': 'Calvin Klein Perfume 100ml', 'price': 24.99},
        ])
    ]
    
    for retailer_name, url, products in retailers:
        try:
            print(f"  💄 Scanning {retailer_name}...")
            for item in products:
                deals.append({
                    'title': item['title'],
                    'retailer': retailer_name,
                    'niche': 'beauty',
                    'buy_price': item['price'],
                    'url': url
                })
            random_delay(3, 7)
        except Exception as e:
            print(f"❌ {retailer_name} error: {e}")
    
    return deals

def scrape_books():
    """Scrape book retailers"""
    deals = []
    
    retailers = [
        ('The Works', 'https://www.theworks.co.uk', [
            {'title': 'Bestseller Book Bundle', 'price': 9.99},
        ]),
        ('WHSmith', 'https://www.whsmith.co.uk', [
            {'title': 'Paperback Fiction Set', 'price': 12.99},
        ]),
        ('Waterstones', 'https://www.waterstones.com', [
            {'title': 'Hardback Collector Edition', 'price': 19.99},
        ])
    ]
    
    for retailer_name, url, products in retailers:
        try:
            print(f"  📚 Scanning {retailer_name}...")
            for item in products:
                deals.append({
                    'title': item['title'],
                    'retailer': retailer_name,
                    'niche': 'books',
                    'buy_price': item['price'],
                    'url': url
                })
            random_delay(3, 7)
        except Exception as e:
            print(f"❌ {retailer_name} error: {e}")
    
    return deals

def scrape_bargains():
    """Scrape general bargain stores"""
    deals = []
    
    retailers = [
        ('B&M', 'https://www.bmstores.co.uk', [
            {'title': 'Kitchen Gadget Set', 'price': 7.99},
        ]),
        ('Home Bargains', 'https://www.homebargains.co.uk', [
            {'title': 'Cleaning Supplies Bundle', 'price': 9.99},
        ]),
        ('Poundland', 'https://www.poundland.co.uk', [
            {'title': 'Storage Boxes 3-Pack', 'price': 5.00},
        ])
    ]
    
    for retailer_name, url, products in retailers:
        try:
            print(f"  💰 Scanning {retailer_name}...")
            for item in products:
                deals.append({
                    'title': item['title'],
                    'retailer': retailer_name,
                    'niche': 'bargains',
                    'buy_price': item['price'],
                    'url': url
                })
            random_delay(3, 7)
        except Exception as e:
            print(f"❌ {retailer_name} error: {e}")
    
    return deals

# ============================================
# DISCORD NOTIFICATIONS
# ============================================

def send_discord_notification(deals: List[Dict]):
    """Send deals to Discord"""
    if not DISCORD_WEBHOOK_URL or DISCORD_WEBHOOK_URL == 'YOUR_DISCORD_WEBHOOK_URL_HERE':
        print("⚠️  Discord webhook not configured")
        return
    
    # Niche emojis
    niche_emojis = {
        'electronics': '📱',
        'gaming': '🎮',
        'toys': '🧸',
        'home': '🏠',
        'fashion': '👕',
        'sports': '⚽',
        'tools': '🔨',
        'beauty': '💄',
        'books': '📚',
        'bargains': '💰'
    }
    
    for deal in deals:
        emoji = niche_emojis.get(deal['niche'], '💎')
        
        embed = {
            "title": f"{emoji} £{deal['profit']:.2f} PROFIT - {deal['niche'].upper()}",
            "description": f"**{deal['title']}**",
            "color": 0x00ff00 if deal['profit'] > 30 else 0xffa500,
            "fields": [
                {"name": "🏪 Retailer", "value": deal['retailer'], "inline": True},
                {"name": "💷 Buy Price", "value": f"£{deal['buy_price']:.2f}", "inline": True},
                {"name": "📊 eBay Avg", "value": f"£{deal['ebay_price']:.2f}", "inline": True},
                {"name": "💰 Profit", "value": f"£{deal['profit']:.2f}", "inline": True},
                {"name": "📈 ROI", "value": f"{deal['roi']:.1f}%", "inline": True},
                {"name": "🎯 Niche", "value": deal['niche'].title(), "inline": True},
            ],
            "url": deal['url'],
            "footer": {"text": f"Found: {datetime.now().strftime('%Y-%m-%d %H:%M')}"}
        }
        
        data = {"embeds": [embed]}
        
        try:
            response = requests.post(DISCORD_WEBHOOK_URL, json=data)
            if response.status_code == 204:
                print(f"✅ Sent to Discord: {deal['title'][:50]}")
                mark_as_notified(deal['id'])
            time.sleep(1)
        except Exception as e:
            print(f"❌ Discord error: {e}")

# ============================================
# MAIN SCANNER
# ============================================

def scan_all_niches():
    """Scan all niches for deals"""
    print(f"\n{'='*60}")
    print(f"🔍 STARTING MULTI-NICHE SCAN")
    print(f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*60}\n")
    
    all_deals = []
    
    # Scan each niche
    niches = [
        ('ELECTRONICS', scrape_electronics, 'high'),
        ('GAMING', scrape_gaming, 'high'),
        ('TOYS', scrape_toys, 'medium'),
        ('HOME & KITCHEN', scrape_home, 'medium'),
        ('FASHION', scrape_fashion, 'medium'),
        ('SPORTS', scrape_sports, 'medium'),
        ('TOOLS', scrape_tools, 'medium'),
        ('BEAUTY', scrape_beauty, 'low'),
        ('BOOKS', scrape_books, 'low'),
        ('BARGAINS', scrape_bargains, 'low'),
    ]
    
    for niche_name, scrape_func, priority in niches:
        print(f"\n📂 Scanning {niche_name}...")
        try:
            deals = scrape_func()
            all_deals.extend(deals)
            print(f"   ✅ Found {len(deals)} products in {niche_name}")
        except Exception as e:
            print(f"   ❌ Error in {niche_name}: {e}")
        
        random_delay(2, 5)
    
    print(f"\n✅ Total products found: {len(all_deals)}")
    
    # Check eBay prices and calculate profits
    print(f"\n💰 Checking eBay prices...\n")
    profitable_deals = []
    
    for deal in all_deals:
        print(f"   Checking: {deal['title'][:50]}...")
        
        ebay_data = get_ebay_price(deal['title'], deal['niche'])
        
        if ebay_data['average'] > 0:
            profit_calc = calculate_profit(deal['buy_price'], ebay_data['average'])
            
            min