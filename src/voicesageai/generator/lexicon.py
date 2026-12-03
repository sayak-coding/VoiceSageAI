"""Phrase banks for synthetic customer text in English (en), Hinglish and Hindi (hi).

Slots: {product} {days} {amt}. Every theme in contracts/theme_taxonomy.yaml has cores here.
"""

CORES = {
    "delivery_delay": {
        "en": [
            "My {product} arrived {days} days late.",
            "Delivery was supposed to take 3 days but it took over a week.",
            "Order is stuck and the tracking has not updated for {days} days.",
            "The courier kept rescheduling and the delivery was delayed again and again.",
            "Got the package way past the promised date. Delivery is a joke.",
        ],
        "hinglish": [
            "Mera {product} {days} din late aaya.",
            "Delivery ka time bola tha 3 din, aaya poore hafte baad.",
            "Tracking {days} din se update hi nahi hui, parcel kahan hai?",
            "Courier wale baar baar delivery date badalte rahe.",
        ],
        "hi": [
            "मेरा ऑर्डर {days} दिन देरी से पहुँचा।",
            "डिलीवरी की तारीख निकल गई लेकिन पार्सल अब तक नहीं आया।",
            "कूरियर वाले बार-बार डिलीवरी टालते रहे।",
        ],
    },
    "damaged_packaging": {
        "en": [
            "The {product} arrived damaged, the box was completely crushed.",
            "Packaging was torn and the item inside was broken.",
            "Received a dented package and the seal was already open.",
            "Product got damaged in transit, no bubble wrap at all.",
            "The box looked like it had been dropped from a height.",
        ],
        "hinglish": [
            "{product} toota hua aaya, packing bilkul kharab thi.",
            "Dabba pichak ke aaya, andar ka saaman damage tha.",
            "Packet khula hua tha aur item par scratches the.",
            "Transit mein saaman toot gaya, packing hi theek se nahi thi.",
        ],
        "hi": [
            "सामान टूटा हुआ पहुँचा, पैकिंग बहुत खराब थी।",
            "डिब्बा पूरी तरह पिचका हुआ था और अंदर का सामान खराब निकला।",
            "पैकेट पहले से खुला हुआ मिला।",
        ],
    },
    "wrong_item": {
        "en": [
            "I ordered a {product} but received a completely different item.",
            "Wrong product delivered, the colour and size are not what I selected.",
            "They sent me someone else's order.",
            "Got the wrong item in the box, nothing like what I ordered.",
            "Received a different brand than what was listed.",
        ],
        "hinglish": [
            "Order kiya tha {product}, bhej diya bilkul alag item.",
            "Galat product aa gaya, color aur size dono alag hain.",
            "Box mein kuch aur hi saaman nikla.",
            "Jo maanga tha wo nahi mila, kisi aur ka order bhej diya.",
        ],
        "hi": [
            "मैंने {product} मँगाया था लेकिन बिल्कुल अलग सामान आ गया।",
            "गलत प्रोडक्ट डिलीवर हुआ।",
            "डिब्बे में कुछ और ही सामान निकला।",
        ],
    },
    "poor_quality": {
        "en": [
            "The quality of this {product} is terrible, it stopped working within a week.",
            "Cheap build quality, feels nothing like the price I paid.",
            "Product is defective, it keeps malfunctioning.",
            "Stopped working after a few days. Very poor quality.",
            "Material is flimsy and the finishing is bad.",
        ],
        "hinglish": [
            "{product} ki quality bahut kharab hai, hafte mein hi kaam karna band kar diya.",
            "Build quality ekdum cheap hai, paison ki value nahi.",
            "Product defective nikla, baar baar hang ho raha hai.",
            "Kuch din mein hi kharab ho gaya, bekar quality.",
        ],
        "hi": [
            "इस {product} की गुणवत्ता बहुत खराब है, एक हफ्ते में ही खराब हो गया।",
            "प्रोडक्ट खराब निकला, ठीक से काम नहीं करता।",
            "सामान बहुत घटिया है, पैसे बर्बाद हुए।",
        ],
    },
    "not_as_described": {
        "en": [
            "The {product} looks nothing like the photos on the app.",
            "Description said premium but what I got is a basic version.",
            "Specs listed on the page do not match the actual product.",
            "Size and colour are different from what was shown in the listing.",
            "Misleading product images, the real thing looks cheap.",
        ],
        "hinglish": [
            "{product} photo se bilkul alag dikh raha hai.",
            "Listing mein kuch aur likha tha, product kuch aur hai.",
            "Page par jo specs the wo match nahi karte.",
            "Images mislead karti hain, asli product cheap lag raha hai.",
        ],
        "hi": [
            "प्रोडक्ट फोटो से बिल्कुल अलग निकला।",
            "वर्णन में जो लिखा था वह असली सामान से मेल नहीं खाता।",
            "ऐप पर दिखाए गए रंग से अलग रंग आया।",
        ],
    },
    "size_fit": {
        "en": [
            "The size is way off, I ordered my usual size and it does not fit.",
            "Size chart is wrong, the {product} is at least one size smaller.",
            "Fitting is terrible, had to return it.",
            "Runs very small compared to the size chart on the app.",
            "Sleeves and length are completely off from the chart.",
        ],
        "hinglish": [
            "Size bilkul galat hai, apna usual size mangaya tha fir bhi fit nahi hua.",
            "Size chart galat hai, {product} ek size chhota nikla.",
            "Fitting kharab hai, return karna pada.",
            "Size chart se kaafi chhota aata hai ye.",
        ],
        "hi": [
            "साइज बिल्कुल गलत है, मेरे नाप का फिट नहीं आया।",
            "साइज चार्ट गलत है, कपड़ा एक साइज छोटा निकला।",
            "फिटिंग खराब है इसलिए वापस करना पड़ा।",
        ],
    },
    "stale_expired": {
        "en": [
            "The {product} was close to expiry when delivered.",
            "Got stale items, there was a bad smell when I opened the pack.",
            "Expired product delivered, the date had already passed.",
            "Vegetables and packaged items were not fresh at all.",
            "The dairy products arrived spoiled.",
        ],
        "hinglish": [
            "{product} expiry ke bilkul paas tha jab deliver hua.",
            "Saaman baasi tha, pack kholte hi badbu aayi.",
            "Expire ho chuka product bhej diya.",
            "Sabzi aur packet wale items fresh nahi the.",
        ],
        "hi": [
            "डिलीवरी के समय {product} की एक्सपायरी नज़दीक थी।",
            "सामान बासी था, पैक खोलते ही बदबू आई।",
            "एक्सपायर हो चुका सामान भेज दिया।",
        ],
    },
    "refund_delay": {
        "en": [
            "I returned the item {days} days ago and the refund still has not come.",
            "Refund is taking forever, support keeps saying 7 to 10 days.",
            "Money has not been credited back even after the return was picked up.",
            "Still waiting for my refund, this is unacceptable.",
            "Return accepted but the refund is stuck. Nobody can tell me when I will get my money.",
        ],
        "hinglish": [
            "Return kiye {days} din ho gaye, refund abhi tak nahi aaya.",
            "Refund mein bahut time lag raha hai, bolte hain 7-10 din.",
            "Return pickup ho gaya par paisa wapas nahi aaya.",
            "Refund ka intezaar hai, koi batata hi nahi kab milega.",
        ],
        "hi": [
            "वापसी के {days} दिन बाद भी रिफंड नहीं आया।",
            "रिफंड में बहुत देर हो रही है, हर बार 7-10 दिन बताते हैं।",
            "सामान वापस ले गए लेकिन पैसे अभी तक नहीं मिले।",
        ],
    },
    "return_pickup_issue": {
        "en": [
            "Return pickup was scheduled three times and nobody turned up.",
            "The pickup agent refused to take the {product} back.",
            "Return request got cancelled automatically without any reason.",
            "Had to chase for days just to get the return picked up.",
        ],
        "hinglish": [
            "Return pickup teen baar schedule hua, koi aaya hi nahi.",
            "Pickup wale ne {product} wapas lene se mana kar diya.",
            "Return request apne aap cancel ho gayi bina kisi wajah ke.",
        ],
        "hi": ["रिटर्न पिकअप तीन बार तय हुआ लेकिन कोई नहीं आया।", "पिकअप वाले ने सामान वापस लेने से मना कर दिया।"],
    },
    "payment_failure": {
        "en": [
            "Payment failed twice at checkout and the money got deducted anyway.",
            "Could not complete the payment, the gateway kept timing out.",
            "UPI payment keeps failing on the website, tried five times.",
            "Checkout is broken, the payment page just hangs.",
        ],
        "hinglish": [
            "Checkout par payment do baar fail hui aur paise kat gaye.",
            "Payment complete hi nahi hua, gateway time out hota raha.",
            "UPI payment baar baar fail ho raha hai, paanch baar try kiya.",
            "Payment page hang ho jata hai.",
        ],
        "hi": ["पेमेंट दो बार फेल हो गया और पैसे कट गए।", "भुगतान पूरा नहीं हो पाया, गेटवे बार-बार अटक गया।"],
    },
    "double_charge": {
        "en": [
            "I was charged twice for the same order.",
            "Amount got deducted two times, please refund the extra charge.",
            "Double payment taken from my account for one order.",
        ],
        "hinglish": [
            "Ek hi order ke liye do baar paise kat gaye.",
            "Amount do baar deduct hua, extra charge wapas karo.",
            "Mere account se ek order ka double payment ho gaya.",
        ],
        "hi": ["एक ही ऑर्डर के लिए दो बार पैसे कट गए।", "मेरे खाते से दोहरा भुगतान हो गया।"],
    },
    "price_discrepancy": {
        "en": [
            "The price at checkout was higher than what was shown on the product page.",
            "Saw one price in the listing and was charged another.",
            "The discount shown on the {product} disappeared at payment.",
            "Price changed after I added the item to the cart.",
        ],
        "hinglish": [
            "Checkout par price product page se zyada tha.",
            "Listing mein alag price tha, charge alag hua.",
            "{product} par jo discount dikhaya tha wo payment ke time gayab ho gaya.",
            "Cart mein daalte hi price badal gaya.",
        ],
        "hi": ["चेकआउट पर कीमत प्रोडक्ट पेज से ज़्यादा थी।", "लिस्टिंग में कुछ और कीमत थी, चार्ज कुछ और हुआ।"],
    },
    "hidden_charges": {
        "en": [
            "Surprise shipping fee of Rs {amt} appeared at the very last step.",
            "Hidden charges added at checkout, the final amount was much higher.",
            "Why is there an extra handling fee that was never shown earlier?",
            "The delivery charge was not mentioned until I was about to pay.",
        ],
        "hinglish": [
            "Aakhri step par Rs {amt} ka shipping fee achanak aa gaya.",
            "Checkout par hidden charges jod diye, final amount bahut zyada tha.",
            "Ye extra handling fee pehle kahin dikhaya hi nahi.",
            "Delivery charge payment ke time hi bataya.",
        ],
        "hi": ["आखिरी चरण में Rs {amt} का शिपिंग शुल्क अचानक जुड़ गया।", "चेकआउट पर छिपे हुए चार्ज जोड़ दिए गए।"],
    },
    "app_crash": {
        "en": [
            "The app keeps crashing every time I try to place an order.",
            "App freezes on the payment screen, had to restart three times.",
            "The latest app update is full of bugs, it closes on its own.",
            "Cannot even open my cart, the app just crashes.",
        ],
        "hinglish": [
            "Order dene ki koshish karte hi app crash ho jata hai.",
            "Payment screen par app freeze ho jata hai, teen baar restart kiya.",
            "Naye update ke baad app mein bahut bugs hain, apne aap band ho jata hai.",
            "Cart khulta hi nahi, app crash ho jata hai.",
        ],
        "hi": ["ऑर्डर करते ही ऐप बार-बार क्रैश हो जाता है।", "पेमेंट स्क्रीन पर ऐप अटक जाता है।"],
    },
    "checkout_bug": {
        "en": [
            "Coupon code will not apply even though it is valid.",
            "Address selection glitch at checkout, it kept resetting.",
            "Promo discount was not applied at the final step.",
        ],
        "hinglish": [
            "Coupon code valid hai fir bhi apply nahi ho raha.",
            "Checkout par address baar baar reset ho jata hai.",
            "Promo discount aakhri step par laga hi nahi.",
        ],
        "hi": ["कूपन कोड सही होने के बावजूद लागू नहीं हो रहा।", "चेकआउट पर पता बार-बार रीसेट हो जाता है।"],
    },
    "unresponsive_support": {
        "en": [
            "Customer support is not responding, I have been waiting for {days} days.",
            "No reply to my emails and the chat just goes silent.",
            "Raised a ticket and nobody got back to me.",
            "Called support four times and nobody picked up.",
            "Support keeps closing my ticket without solving anything.",
        ],
        "hinglish": [
            "Customer support reply hi nahi kar raha, {days} din se wait kar raha hoon.",
            "Email ka jawab nahi aata aur chat bhi chup ho jati hai.",
            "Ticket raise kiya par kisi ne wapas contact nahi kiya.",
            "Chaar baar call kiya, kisi ne phone nahi uthaya.",
        ],
        "hi": [
            "कस्टमर सपोर्ट जवाब नहीं दे रहा, {days} दिन से इंतज़ार कर रहा हूँ।",
            "टिकट डाला लेकिन किसी ने वापस संपर्क नहीं किया।",
            "चार बार कॉल किया, किसी ने फोन नहीं उठाया।",
        ],
    },
    "rude_support": {
        "en": [
            "The support agent was rude and dismissive.",
            "The agent spoke very impolitely and just read from a script.",
            "Nobody listened to my problem, the executive hung up on me.",
        ],
        "hinglish": [
            "Support agent ka behaviour rude tha.",
            "Agent ne bahut badtameezi se baat ki, bas script padh raha tha.",
            "Meri baat kisi ne suni hi nahi, executive ne phone kaat diya.",
        ],
        "hi": ["सपोर्ट एजेंट का व्यवहार बहुत रूखा था।", "मेरी समस्या किसी ने सुनी ही नहीं, फोन काट दिया।"],
    },
    "other_negative": {
        "en": [
            "Overall a bad experience.",
            "Not worth it. I expected much more.",
            "Really not satisfied with this purchase.",
            "Nothing went right with this order.",
        ],
        "hinglish": [
            "Overall experience kharab raha.",
            "Paisa vasool nahi, bahut zyada expect kiya tha.",
            "Is purchase se bilkul satisfied nahi hoon.",
        ],
        "hi": ["कुल मिलाकर अनुभव खराब रहा।", "इस खरीद से बिल्कुल संतुष्ट नहीं हूँ।"],
    },
    "fast_delivery": {
        "en": [
            "Delivery was super quick, got the {product} a day early.",
            "Arrived much earlier than promised, impressive.",
            "Fast and smooth delivery, packed well too.",
            "Ordered in the morning and it was at my door by evening.",
        ],
        "hinglish": [
            "Delivery ekdum fast thi, {product} ek din pehle hi mil gaya.",
            "Promise se pehle hi aa gaya, badhiya.",
            "Fast aur smooth delivery, packing bhi achhi thi.",
            "Subah order kiya aur shaam tak ghar pahunch gaya.",
        ],
        "hi": ["डिलीवरी बहुत तेज़ थी, {product} एक दिन पहले ही मिल गया।", "वादे से पहले ही सामान पहुँच गया।"],
    },
    "great_quality": {
        "en": [
            "The {product} is excellent, the quality is far better than expected.",
            "Superb build quality and it works perfectly.",
            "Really happy with the quality, totally worth buying.",
            "The product looks premium and feels very sturdy.",
        ],
        "hinglish": [
            "{product} ek number hai, quality expect se kaafi better hai.",
            "Build quality zabardast hai aur ekdum perfect kaam karta hai.",
            "Quality se bahut khush hoon, paisa vasool.",
            "Premium lagta hai aur kaafi solid hai.",
        ],
        "hi": ["{product} बहुत बढ़िया है, गुणवत्ता उम्मीद से कहीं बेहतर है।", "क्वालिटी से बहुत खुश हूँ, पैसा वसूल।"],
    },
    "good_value": {
        "en": [
            "Great price for what you get, real value for money.",
            "Got a solid discount and the product is still top class.",
            "Cheaper than other stores and equally good.",
            "Excellent deal, will wait for the next sale to buy more.",
        ],
        "hinglish": [
            "Is price mein jo mil raha hai wo ekdum paisa vasool hai.",
            "Achha discount mila aur product bhi top class hai.",
            "Dusri jagah se sasta mila aur utna hi achha.",
            "Bahut badhiya deal thi, agle sale ka wait karunga.",
        ],
        "hi": ["इस कीमत पर जो मिला वह पूरा पैसा वसूल है।", "अच्छी छूट मिली और प्रोडक्ट भी शानदार है।"],
    },
    "helpful_support": {
        "en": [
            "Support resolved my issue within hours, very helpful team.",
            "The agent was polite and sorted out the problem quickly.",
            "Impressed with how fast customer service replied and fixed it.",
            "Great support, they even called back to confirm the refund.",
        ],
        "hinglish": [
            "Support ne kuch hi ghanton mein problem solve kar di, bahut helpful team.",
            "Agent polite tha aur jaldi sab theek kar diya.",
            "Customer service ne bahut tezi se reply karke fix kiya.",
            "Badhiya support, refund confirm karne ke liye call bhi kiya.",
        ],
        "hi": ["सपोर्ट ने कुछ ही घंटों में समस्या हल कर दी, बहुत मददगार टीम।", "एजेंट विनम्र था और जल्दी समाधान कर दिया।"],
    },
    "other_positive": {
        "en": [
            "Very satisfied with this purchase.",
            "Great experience overall.",
            "Happy with everything, will order again.",
            "Smooth shopping from start to finish.",
        ],
        "hinglish": [
            "Is purchase se bahut satisfied hoon.",
            "Overall experience badhiya raha.",
            "Sab kuch achha tha, phir order karunga.",
            "Shuru se aakhir tak smooth shopping.",
        ],
        "hi": ["इस खरीद से बहुत संतुष्ट हूँ।", "कुल मिलाकर अनुभव अच्छा रहा।", "सब कुछ बढ़िया था, दोबारा ऑर्डर करूँगा।"],
    },
    "general_neutral": {
        "en": [
            "It is okay, nothing special.",
            "Average product for the price.",
            "Does the job, not great, not bad.",
            "Fine. Works as expected.",
            "Decent but I have seen better.",
        ],
        "hinglish": [
            "Theek-thaak hai, kuch khaas nahi.",
            "Price ke hisaab se average product hai.",
            "Kaam chal jata hai, na bahut achha na bura.",
            "Chalega, kaam kar raha hai.",
        ],
        "hi": ["ठीक-ठाक है, कुछ खास नहीं।", "कीमत के हिसाब से औसत प्रोडक्ट है।"],
    },
}

# Extra topical cores so one batch of defective audio reads coherently.
AUDIO_EXTRA = {
    "en": ["Sound crackles and the left side died within days.", "Bass is gone and there is a constant buzzing noise."],
    "hinglish": [
        "Awaaz mein kharkharahat hai aur ek side band ho gayi.",
        "Bass nahi hai aur buzzing sound aati rehti hai.",
    ],
    "hi": ["आवाज़ में खड़खड़ाहट है और एक साइड बंद हो गई।"],
}

# Support-ticket inquiries with no incident behind them.
INQUIRY = {
    "en": [
        "Where is my order? The tracking shows no movement.",
        "Need to change the delivery address.",
        "How can I get the invoice for my order?",
        "Please tell me the status of my order.",
        "I want to cancel one item from my order.",
    ],
    "hinglish": [
        "Mera order kahan hai? Tracking mein koi movement nahi dikh raha.",
        "Delivery address change karna hai.",
        "Order ka invoice kaise milega?",
        "Mere order ka status batayiye.",
    ],
    "hi": ["मेरा ऑर्डर कहाँ है? ट्रैकिंग में कोई बदलाव नहीं दिख रहा।", "डिलीवरी का पता बदलना है।", "ऑर्डर का इनवॉइस कैसे मिलेगा?"],
}

OPENERS = {
    "negative": {
        "en": [
            "Very disappointed.",
            "Not happy at all.",
            "Worst experience.",
            "Honestly expected better.",
            "Terrible.",
            "Disappointing experience.",
        ],
        "hinglish": ["Bahut bura experience.", "Bilkul mazza nahi aaya.", "Kharab service yaar.", "Disappointed hoon."],
        "hi": ["बहुत निराशाजनक अनुभव।", "बिल्कुल अच्छा नहीं लगा।", "बहुत खराब सेवा।"],
    },
    "positive": {
        "en": ["Loved it!", "Very happy.", "Great experience.", "Impressed.", "Highly recommend."],
        "hinglish": ["Bahut badhiya!", "Maza aa gaya.", "Ekdum mast experience."],
        "hi": ["बहुत बढ़िया!", "मज़ा आ गया।", "शानदार अनुभव।"],
    },
    "neutral": {
        "en": ["Okay.", "Mixed feelings.", "So-so."],
        "hinglish": ["Theek hai.", "Mixed feelings hain.", "Chalta hai."],
        "hi": ["ठीक है।", "मिला-जुला अनुभव।"],
    },
}
CLOSERS = {
    "negative": {
        "en": ["Will not order again.", "Please fix this.", "Do better.", "Never again.", "Please look into it."],
        "hinglish": ["Dobara order nahi karunga.", "Please fix karo.", "Ye sab theek karo."],
        "hi": ["दोबारा ऑर्डर नहीं करूँगा।", "कृपया इसे ठीक करें।"],
    },
    "positive": {
        "en": ["Will order again.", "Keep it up!", "Thank you.", "Recommended."],
        "hinglish": ["Phir order karunga.", "Aise hi chalte raho!", "Shukriya."],
        "hi": ["दोबारा ऑर्डर करूँगा।", "धन्यवाद।"],
    },
    "neutral": {
        "en": ["Might order again.", "Let us see."],
        "hinglish": ["Dekhte hain phir se order karenge ya nahi.", "Chalega."],
        "hi": ["देखते हैं।"],
    },
}
SOFTENERS = {
    "en": ["Not a big issue though.", "Still, it works fine.", "I can live with it."],
    "hinglish": ["Itna bada issue nahi hai.", "Phir bhi chalega, kaam ho jata hai."],
    "hi": ["बहुत बड़ी बात नहीं है।", "फिर भी चल जाएगा।"],
}
CONNECT_NEG2 = {
    "en": [" Also, ", " On top of that, ", " And "],
    "hinglish": [" Upar se, ", " Aur haan, ", " Saath hi "],
    "hi": [" इसके अलावा, ", " ऊपर से, "],
}
CONNECT_CONTRAST = {"en": [" However, ", " But "], "hinglish": [" Lekin ", " Par "], "hi": [" लेकिन ", " पर "]}
SARCASM_OPEN = {
    "en": [
        "Wow, amazing service.",
        "Great job, truly world class.",
        "Fantastic, just what I wanted.",
        "Thanks a lot for ruining my week.",
    ],
    "hinglish": ["Waah kya service hai.", "Shabaash, ekdum top class.", "Bahut badhiya, yahi chahiye tha."],
}
SARCASM_CLOSE = {
    "en": ["Really appreciate it.", "Thanks for nothing.", "Truly great."],
    "hinglish": ["Dil khush kar diya.", "Bahut shukriya."],
}
TICKET_OPEN = {
    "en": ["Hello team,", "Hi,", "Dear support,", "Request:", "Urgent:"],
    "hinglish": ["Hello team,", "Namaste,", "Sir/Madam,", "Please help:"],
    "hi": ["नमस्ते,", "सपोर्ट टीम,"],
}
TICKET_CLOSE = {
    "en": [
        "Please resolve this at the earliest.",
        "Kindly look into this and update me.",
        "Need a refund or replacement.",
        "Awaiting your response.",
    ],
    "hinglish": ["Please jaldi solve karo.", "Kripya update dijiye.", "Refund ya replacement chahiye."],
    "hi": ["कृपया जल्द समाधान करें।", "कृपया अपडेट दें।"],
}
ORDERED_PREFIX = {
    "en": ["I ordered the {product} last week.", "Ordered a {product} recently."],
    "hinglish": ["Pichle hafte {product} order kiya tha."],
    "hi": ["पिछले हफ्ते {product} मँगाया था।"],
}
EMOJI = {"negative": ["😡", "😞", "👎", "😤", "🤦"], "positive": ["👍", "😊", "❤️", "🙏", "👌"], "neutral": ["😐", "🙂"]}
HASHTAGS = ["#InsightRetail", "#CustomerService", "#OnlineShopping", "#ConsumerRights"]
SPAM_TEXTS = [
    "Visit http://bit.ly/free-gift-now for exclusive free vouchers!!!",
    "Earn Rs 5000 daily from home, click www.quick-cash-offers.example",
    "BEST PRICE guaranteed. Message us on WhatsApp to buy cheap followers",
    "Great product great product great product buy now buy now",
]


# ---- native-script languages (bn mr te ta gu ur kn or ml pa) -----------------------------------------------------
def _merge_packs() -> None:
    from .packs import MODULES, load

    for lang in MODULES:
        p = load(lang)
        for theme, lines in p["cores"].items():
            CORES[theme][lang] = lines
        AUDIO_EXTRA[lang] = p["audio"]
        INQUIRY[lang] = p["inquiry"]
        for pol, key in (("negative", "neg"), ("positive", "pos"), ("neutral", "neu")):
            OPENERS[pol][lang] = p["open_" + key]
            CLOSERS[pol][lang] = p["close_" + key]
        SOFTENERS[lang] = p["soft"]
        CONNECT_NEG2[lang] = p["neg2"]
        CONNECT_CONTRAST[lang] = p["contrast"]
        TICKET_OPEN[lang] = p["t_open"]
        TICKET_CLOSE[lang] = p["t_close"]
        ORDERED_PREFIX[lang] = p["ordered"]


_merge_packs()
