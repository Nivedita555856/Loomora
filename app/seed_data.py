CATEGORIES = [
    ("Women", "women", "department", "Everyday to occasion wear", "dress", "#b4235a", 1),
    ("Men", "men", "department", "Sharp, easy, made to last", "shirt", "#1e3a8a", 2),
    ("Kids", "kids", "department", "Play-ready and festive-ready", "frock", "#f59e0b", 3),
    ("Footwear", "footwear", "department", "Sneakers, heels and juttis", "sneakers", "#0f766e", 4),
    ("Accessories", "accessories", "department", "Bags, watches and jewellery", "handbag", "#7c2d12", 5),
    ("Ethnic Wear", "ethnic-wear", "style", "Kurtas, sarees and lehengas", "kurta", "#c2410c", 6),
    ("Western Wear", "western-wear", "style", "Dresses, denim and jackets", "jacket", "#334155", 7),
    ("Casual Wear", "casual-wear", "style", "Tees, hoodies and weekend fits", "tshirt", "#15803d", 8),
]

SIZES = {
    "women": ["XS", "S", "M", "L", "XL"],
    "men": ["S", "M", "L", "XL", "XXL"],
    "kids": ["2-3Y", "4-5Y", "6-7Y", "8-9Y"],
    "shoes_w": ["UK4", "UK5", "UK6", "UK7", "UK8"],
    "shoes_m": ["UK7", "UK8", "UK9", "UK10", "UK11"],
    "free": ["Free"],
}

C = {
    "Ruby": "#b4235a", "Marigold": "#d97706", "Teal": "#0f766e", "Indigo": "#1e3a8a", "Ivory": "#f5f0e6",
    "Black": "#111827", "White": "#f8fafc", "Olive": "#4d5d2a", "Blush": "#e8a3b1", "Sky": "#7fb3d5",
    "Mustard": "#ca8a04", "Maroon": "#7f1d1d", "Emerald": "#047857", "Navy": "#1e293b", "Grey": "#6b7280",
    "Beige": "#d6c3a3", "Lavender": "#a78bfa", "Coral": "#f97362", "Tan": "#a16207", "Denim": "#3b5b8c",
    "Gold": "#c99a2e", "Silver": "#9ca3af", "Brown": "#78350f", "Mint": "#86c5a8", "Rust": "#b45309",
}

PRODUCTS = [
    ("Anaya Paisley Cotton Kurta", "women", "ethnic-wear", "kurta", "paisley", "Pure cotton", 1999, 999, ["Ruby", "Marigold", "Teal"], "women", "festive,summer", True, True, "A breezy straight-cut kurta with hand-block inspired paisley print and a contrast hem."),
    ("Meera Embroidered Anarkali Kurta", "women", "ethnic-wear", "kurta", "embroidered", "Viscose rayon", 3499, 1749, ["Maroon", "Emerald"], "women", "festive,wedding", False, True, "Flared anarkali silhouette with tonal embroidery and a gold-tone border."),
    ("Ira Floral A-Line Kurta", "women", "ethnic-wear", "kurta", "floral", "Cotton blend", 1499, 899, ["Blush", "Sky", "Mint"], "women", "summer,weekend", True, False, "Soft floral print kurta that moves easily from desk to dinner."),
    ("Saanvi Banarasi Silk Saree", "women", "ethnic-wear", "saree", "embroidered", "Art silk", 6999, 3499, ["Ruby", "Emerald", "Indigo"], "free", "festive,wedding", False, True, "Rich zari-weave saree with a contrast pallu and an unstitched blouse piece."),
    ("Kaveri Printed Georgette Saree", "women", "ethnic-wear", "saree", "polka", "Georgette", 2999, 1299, ["Navy", "Coral"], "free", "festive,summer", True, False, "Lightweight georgette saree with playful polka print and a woven border."),
    ("Rhea Mirror-Work Lehenga Set", "women", "ethnic-wear", "lehenga", "embroidered", "Silk blend", 12999, 6499, ["Ruby", "Lavender"], "women", "wedding,festive", False, True, "Flared lehenga with mirror-work blouse and an embroidered hem band."),
    ("Tara Festive Lehenga Set", "women", "ethnic-wear", "lehenga", "paisley", "Cotton silk", 8999, 5399, ["Marigold", "Teal"], "women", "wedding,festive", True, False, "Festive lehenga with gold paisley motifs and a matching blouse."),
    ("Noor Chiffon Dupatta", "accessories", "ethnic-wear", "dupatta", "embroidered", "Chiffon", 1299, 649, ["Ruby", "Ivory", "Mustard"], "free", "festive,wedding", False, False, "Feather-light dupatta with embroidered border and tassel finish."),
    ("Aarav Cotton Kurta", "men", "ethnic-wear", "kurta", "plain", "Pure cotton", 1799, 899, ["Ivory", "Navy", "Olive"], "men", "festive,summer", False, True, "Classic mandarin-collar kurta in breathable cotton."),
    ("Vihaan Jacquard Sherwani", "men", "ethnic-wear", "sherwani", "embroidered", "Jacquard", 14999, 8999, ["Ivory", "Maroon"], "men", "wedding,festive", True, True, "Tailored sherwani with tonal jacquard weave and contrast cuffs."),
    ("Kabir Printed Festive Kurta", "men", "ethnic-wear", "kurta", "paisley", "Cotton silk", 2499, 1249, ["Mustard", "Teal"], "men", "festive", False, False, "Festive kurta with subtle paisley print and wooden buttons."),
    ("Ishaan Nehru Collar Kurta Set", "men", "ethnic-wear", "kurta", "checks", "Linen blend", 2999, 1799, ["Beige", "Sky"], "men", "wedding,weekend", True, False, "Relaxed kurta in a fine check with a coordinated hem band."),
    ("Mira Wrap Midi Dress", "women", "western-wear", "dress", "floral", "Crepe", 2799, 1399, ["Coral", "Navy", "Mint"], "women", "summer,weekend", True, True, "Fit-and-flare midi dress with a tie waist and soft floral print."),
    ("Zoya Polka Sundress", "women", "western-wear", "dress", "polka", "Cotton", 1999, 799, ["Black", "Sky"], "women", "summer", False, False, "Strappy cotton sundress with a twirl-ready skirt."),
    ("Elle Satin Evening Dress", "women", "western-wear", "dress", "plain", "Satin", 4499, 2699, ["Emerald", "Black", "Ruby"], "women", "festive,party", True, False, "Fluid satin dress with a fitted bodice for evenings out."),
    ("Nia Puff-Sleeve Top", "women", "western-wear", "top", "plain", "Cotton poplin", 1299, 649, ["White", "Blush", "Lavender"], "women", "summer,office", False, True, "Crisp poplin top with soft puff sleeves."),
    ("Ava Striped Blouse", "women", "western-wear", "top", "stripes", "Viscose", 1499, 749, ["Navy", "Rust"], "women", "office,weekend", True, False, "Easy blouse with vertical stripes for a lengthening line."),
    ("Kiara High-Rise Wide Jeans", "women", "western-wear", "jeans", "denim", "Stretch denim", 2699, 1499, ["Denim", "Black"], "women", "weekend", False, True, "High-rise wide-leg jeans in comfortable stretch denim."),
    ("Sana Pleated Midi Skirt", "women", "western-wear", "skirt", "plain", "Georgette", 1999, 999, ["Mustard", "Olive", "Blush"], "women", "office,summer", True, False, "Sunray-pleated skirt with an elastic waistband."),
    ("Riya Cropped Denim Jacket", "women", "western-wear", "jacket", "denim", "Cotton denim", 3299, 1979, ["Denim", "White"], "women", "winter,weekend", False, False, "Cropped denim jacket with a classic button front."),
    ("Arjun Oxford Shirt", "men", "western-wear", "shirt", "plain", "Oxford cotton", 1999, 1099, ["White", "Sky", "Blush"], "men", "office", False, True, "Button-down Oxford shirt that works with denim or chinos."),
    ("Dev Checked Flannel Shirt", "men", "western-wear", "shirt", "checks", "Brushed cotton", 2199, 1099, ["Maroon", "Navy", "Olive"], "men", "winter,weekend", True, False, "Soft brushed flannel in a heritage check."),
    ("Rohan Striped Linen Shirt", "men", "western-wear", "shirt", "stripes", "Linen blend", 2499, 1499, ["Sky", "Beige"], "men", "summer,office", True, True, "Breathable linen-blend shirt with fine stripes."),
    ("Neel Slim Tapered Jeans", "men", "western-wear", "jeans", "denim", "Stretch denim", 2999, 1649, ["Denim", "Black", "Grey"], "men", "weekend", False, True, "Slim tapered jeans with just enough stretch."),
    ("Veer Bomber Jacket", "men", "western-wear", "jacket", "plain", "Nylon shell", 4999, 2999, ["Olive", "Black"], "men", "winter", True, False, "Lightweight bomber with ribbed cuffs and a clean front."),
    ("Everyday Crew Tee", "men", "casual-wear", "tshirt", "plain", "Supima cotton", 799, 499, ["White", "Black", "Navy", "Olive"], "men", "summer,weekend,basics", False, True, "Heavyweight crew-neck tee you will reach for every day."),
    ("Breton Stripe Tee", "women", "casual-wear", "tshirt", "stripes", "Cotton jersey", 999, 549, ["Navy", "Ruby"], "women", "summer,weekend,basics", True, False, "Classic Breton stripes on a relaxed jersey tee."),
    ("Weekend Pullover Hoodie", "men", "casual-wear", "hoodie", "plain", "Cotton fleece", 2499, 1299, ["Grey", "Navy", "Rust"], "men", "winter,weekend", True, True, "Brushed fleece hoodie with a kangaroo pocket."),
    ("Cloud Fleece Hoodie", "women", "casual-wear", "hoodie", "plain", "Cotton fleece", 2499, 1399, ["Lavender", "Mint", "Black"], "women", "winter,weekend", False, False, "Cosy oversized hoodie in a soft brushed fleece."),
    ("Graphic Polka Tee", "women", "casual-wear", "tshirt", "polka", "Cotton jersey", 899, 499, ["White", "Blush"], "women", "summer,basics", False, False, "Relaxed tee with an all-over dot print."),
    ("Easy Jogger Pants", "men", "casual-wear", "jeans", "plain", "French terry", 1799, 899, ["Grey", "Black"], "men", "weekend,basics", True, False, "Tapered joggers with a drawstring waist."),
    ("Little Lotus Frock", "kids", "ethnic-wear", "frock", "floral", "Cotton", 1299, 649, ["Ruby", "Marigold"], "kids", "festive,summer", True, True, "Twirly festive frock with a contrast waist sash."),
    ("Mini Kurta Pyjama Set", "kids", "ethnic-wear", "kurta", "plain", "Cotton silk", 1599, 899, ["Mustard", "Ivory"], "kids", "festive,wedding", False, True, "Festive kurta for little ones, soft on the skin."),
    ("Rainbow Play Tee and Shorts", "kids", "casual-wear", "kidsset", "plain", "Organic cotton", 999, 499, ["Sky", "Coral", "Mint"], "kids", "summer,weekend,basics", True, False, "Easy tee-and-shorts set for all-day play."),
    ("Sunny Polka Dress", "kids", "western-wear", "frock", "polka", "Cotton", 1199, 599, ["Blush", "Lavender"], "kids", "summer", False, False, "Puff-sleeve polka dress with a flared skirt."),
    ("Junior Denim Jacket", "kids", "western-wear", "jacket", "denim", "Cotton denim", 1999, 1199, ["Denim"], "kids", "winter", True, False, "Mini denim jacket with a soft cotton lining."),
    ("Kids Cosy Hoodie", "kids", "casual-wear", "hoodie", "plain", "Cotton fleece", 1499, 799, ["Coral", "Navy"], "kids", "winter,weekend", False, False, "Warm pull-on hoodie with a roomy pocket."),
    ("Stride Everyday Sneakers", "footwear", "casual-wear", "sneakers", "plain", "Knit upper", 3499, 1749, ["White", "Black", "Grey"], "shoes_m", "weekend,basics", False, True, "Lightweight knit sneakers with a cushioned sole."),
    ("Glide Court Sneakers", "footwear", "western-wear", "sneakers", "plain", "Vegan leather", 2999, 1799, ["White", "Blush"], "shoes_w", "weekend", True, False, "Clean court sneakers with a padded collar."),
    ("Aria Block-Heel Pumps", "footwear", "western-wear", "heels", "plain", "Faux suede", 2799, 1399, ["Black", "Ruby", "Beige"], "shoes_w", "party,office", True, True, "Pointed pumps on a comfortable mid heel."),
    ("Rani Embroidered Juttis", "footwear", "ethnic-wear", "juttis", "embroidered", "Leather", 1999, 999, ["Ivory", "Ruby", "Gold"], "shoes_w", "festive,wedding", False, True, "Hand-embroidered juttis with a cushioned insole."),
    ("Raja Classic Mojaris", "footwear", "ethnic-wear", "juttis", "plain", "Leather", 2499, 1499, ["Tan", "Black"], "shoes_m", "festive,wedding", True, False, "Traditional mojaris with a gently curled toe."),
    ("Haven Structured Tote", "accessories", "western-wear", "handbag", "plain", "Vegan leather", 3999, 1999, ["Tan", "Black", "Beige"], "free", "office,weekend", False, True, "Roomy structured tote with a zip pocket inside."),
    ("Zari Potli Bag", "accessories", "ethnic-wear", "handbag", "embroidered", "Silk", 1499, 749, ["Ruby", "Gold"], "free", "festive,wedding", True, False, "Festive potli-inspired bag with zari detailing."),
    ("Meridian Leather Watch", "accessories", "western-wear", "watch", "plain", "Leather strap", 4999, 2999, ["Brown", "Black"], "free", "office", False, True, "Minimal dial watch on a genuine leather strap."),
    ("Coast Square Sunglasses", "accessories", "casual-wear", "sunglasses", "plain", "Acetate", 1999, 999, ["Black", "Tan"], "free", "summer", True, False, "UV-protective square sunglasses with acetate frames."),
    ("Chandni Jhumka Earrings", "accessories", "ethnic-wear", "earrings", "plain", "Gold-plated brass", 1299, 599, ["Gold", "Silver"], "free", "festive,wedding", False, True, "Classic jhumkas with delicate bead drops."),
    ("Street Cotton Cap", "accessories", "casual-wear", "cap", "plain", "Cotton twill", 699, 499, ["Black", "Beige", "Navy"], "free", "summer,weekend", True, False, "Six-panel cotton cap with an adjustable strap."),
]

LIGHTNING_PRODUCTS = ["Mira Wrap Midi Dress", "Stride Everyday Sneakers", "Haven Structured Tote", "Weekend Pullover Hoodie"]
FESTIVE25_PRODUCTS = [
    "Saanvi Banarasi Silk Saree", "Rhea Mirror-Work Lehenga Set", "Vihaan Jacquard Sherwani", "Meera Embroidered Anarkali Kurta",
    "Rani Embroidered Juttis", "Zari Potli Bag", "Chandni Jhumka Earrings", "Elle Satin Evening Dress",
]

REVIEWERS = ["Priya S.", "Rahul M.", "Ananya K.", "Vikram R.", "Sneha P.", "Arjun D.", "Kavya N.", "Rohit G.", "Divya T.", "Karan B."]
REVIEW_TEXT = [
    (5, "Loved it", "Fabric feels premium and the fit is exactly as described."),
    (5, "Great buy", "Colour is just like the pictures. Got many compliments."),
    (4, "Very nice", "Good quality for the price. Size runs true."),
    (4, "Comfortable", "Comfortable to wear all day. Delivery was quick."),
    (3, "Decent", "Nice design, but the fabric is a little thinner than expected."),
    (5, "Perfect for the occasion", "Wore it to a family function and it looked lovely."),
]
