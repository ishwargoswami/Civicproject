"""Every sentence the assistant can say, in four ways of writing.

Order: English, Hindi, Gujarati, Hinglish (Hindi in Latin letters).
Only say here what the app can really do.
"""
LANGUAGES = ('en', 'hi', 'gu', 'hinglish')


def say(key, lang, **values):
    return TEXTS[key][LANGUAGES.index(lang)].format(**values)


def days(count, lang):
    if count == 0:
        return ('less than a day', '1 दिन से कम', '1 દિવસથી ઓછો સમય', '1 din se kam')[LANGUAGES.index(lang)]
    if lang == 'en':
        return '1 day' if count == 1 else f'{count} days'
    return f"{count} {dict(hi='दिन', gu='દિવસ', hinglish='din')[lang]}"


CATEGORIES = {
    'road_pothole': ('Road & Pothole', 'सड़क और गड्ढे', 'રસ્તો અને ખાડા', 'Sadak aur gadde'),
    'garbage': ('Garbage', 'कचरा', 'કચરો', 'Kachra'),
    'water_drainage': ('Water & Drainage', 'पानी और नाली', 'પાણી અને ગટર', 'Paani aur nali'),
    'streetlight': ('Streetlight', 'स्ट्रीट लाइट', 'સ્ટ્રીટ લાઈટ', 'Street light'),
}

STATUSES = {
    'reported': ('Reported', 'दर्ज हुई', 'નોંધાઈ', 'Darj hui'),
    'assigned': ('Given to someone', 'किसी को सौंपी गई', 'કોઈને સોંપાઈ', 'Kisi ko di gayi'),
    'in_progress': ('Being repaired', 'काम चल रहा है', 'કામ ચાલુ છે', 'Kaam chal raha hai'),
    'resolved': ('Marked as fixed', 'ठीक बताई गई', 'ઠીક થયેલ જણાવાઈ', 'Theek batayi gayi'),
    'reopened': ('Open again', 'फिर से खुली', 'ફરી ખૂલી', 'Phir se khuli'),
    'closed': ('Fixed and confirmed', 'ठीक हुई, पुष्टि हुई', 'ઠીક થઈ, ખાતરી થઈ', 'Theek hui, confirm hui'),
}

# A clear question for each thing the assistant knows. Used for "did you mean"
# and for buttons, so each one must be understood by the assistant itself.
QUESTIONS = {
    'report_issue': ('How do I report a problem?', 'शिकायत कैसे दर्ज करें?', 'ફરિયાદ કેવી રીતે નોંધાવવી?', 'Complaint kaise kare?'),
    'my_issues': ('What happened to my complaint?', 'मेरी शिकायत का क्या हुआ?', 'મારી ફરિયાદનું શું થયું?', 'Meri complaint ka kya hua?'),
    'track_code': ('How do I use a tracking code?', 'ट्रैकिंग कोड से कैसे देखें?', 'ટ્રેકિંગ કોડથી કેવી રીતે જોવું?', 'Tracking code se kaise dekhe?'),
    'nearby_issues': ('Problems near me', 'मेरे आसपास की समस्याएं', 'મારી આસપાસની સમસ્યાઓ', 'Mere aas paas ke issues'),
    'area_summary': ('Summary of my area', 'मेरे इलाके का सारांश', 'મારા વિસ્તારનો સારાંશ', 'Mere area ka summary'),
    'sla_lookup': ('How long does it take to fix?', 'ठीक होने में कितने दिन लगेंगे?', 'ઠીક થતાં કેટલા દિવસ લાગશે?', 'Theek hone me kitne din lagenge?'),
    'routing_lookup': ('Which department handles this?', 'कौन सा विभाग ठीक करेगा?', 'કયો વિભાગ જવાબદાર છે?', 'Kaun sa vibhag theek karega?'),
    'no_response': ('Nobody is responding. What can I do?', 'कोई सुनता नहीं है, क्या करूं?', 'કોઈ સાંભળતું નથી, શું કરવું?', 'Koi sunta nahi hai, kya karu?'),
    'verify_fix': ('It says fixed, but it is not fixed', 'काम नहीं हुआ फिर भी पूरा दिखा रहा है', 'કામ થયું નથી છતાં પૂરું બતાવે છે', 'Kaam nahi hua par resolved dikha raha hai'),
    'support_issue': ('How do I support an issue?', 'समर्थन कैसे करें?', 'સમર્થન કેવી રીતે આપવું?', 'Support kaise kare?'),
    'how_it_works': ('What happens after I report?', 'रिपोर्ट करने के बाद क्या होता है?', 'ફરિયાદ કર્યા પછી શું થાય છે?', 'Report karne ke baad kya hota hai?'),
    'records': ('Track record of officials', 'अधिकारियों का रिकॉर्ड', 'અધિકારીઓનો રેકોર્ડ', 'Officials ka track record'),
    'privacy': ('Will my name be shown?', 'क्या मेरा नाम दिखेगा?', 'મારું નામ દેખાશે?', 'Mera naam dikhega kya?'),
    'account': ('I forgot my password', 'पासवर्ड भूल गया', 'પાસવર્ડ ભૂલી ગયો', 'Password bhul gaya'),
    'officials': ('I am an official. How do I join?', 'मैं अधिकारी हूं, कैसे जुड़ूं?', 'હું અધિકારી છું, કેવી રીતે જોડાવું?', 'Main officer hu, kaise judu?'),
}

BUTTONS = {
    'report': ('Report a problem', 'समस्या दर्ज करें', 'સમસ્યા નોંધાવો', 'Problem report kare'),
    'report_this': ('Report this now', 'इसे अभी दर्ज करें', 'આ હમણાં નોંધાવો', 'Ise abhi report kare'),
    'browse': ('See issues', 'समस्याएं देखें', 'સમસ્યાઓ જુઓ', 'Issues dekhe'),
    'map': ('Open the map', 'नक्शा खोलें', 'નકશો ખોલો', 'Map khole'),
    'track': ('Track a report', 'शिकायत ट्रैक करें', 'ફરિયાદ ટ્રેક કરો', 'Report track kare'),
    'my_page': ('My reports', 'मेरी शिकायतें', 'મારી ફરિયાદો', 'Meri reports'),
    'choose_area': ('Choose my area', 'मेरा इलाका चुनें', 'મારો વિસ્તાર પસંદ કરો', 'Apna area chune'),
    'records': ('See the records', 'रिकॉर्ड देखें', 'રેકોર્ડ જુઓ', 'Record dekhe'),
    'sign_in': ('Sign in', 'साइन इन करें', 'સાઇન ઇન કરો', 'Sign in kare'),
    'sign_up': ('Create an account', 'खाता बनाएं', 'ખાતું બનાવો', 'Account banaye'),
    'reset': ('Reset password', 'पासवर्ड बदलें', 'પાસવર્ડ બદલો', 'Password reset kare'),
    'join': ('Ask to join', 'जुड़ने का अनुरोध करें', 'જોડાવા વિનંતી કરો', 'Join request bheje'),
    'settings': ('Settings', 'सेटिंग्स', 'સેટિંગ્સ', 'Settings'),
    'privacy': ('Privacy page', 'गोपनीयता पेज', 'ગોપનીયતા પેજ', 'Privacy page'),
    'share': ('Share on WhatsApp', 'WhatsApp पर भेजें', 'WhatsApp પર મોકલો', 'WhatsApp par bheje'),
}

TEXTS = {
    'greeting': (
        'Namaste{name}! How can I help you? Tell me about a problem in your area, or ask about a report.',
        'नमस्ते{name}! मैं आपकी क्या मदद करूं? अपने इलाके की समस्या बताएं या किसी शिकायत के बारे में पूछें।',
        'નમસ્તે{name}! હું તમારી શું મદદ કરું? તમારા વિસ્તારની સમસ્યા જણાવો અથવા કોઈ ફરિયાદ વિશે પૂછો.',
        'Namaste{name}! Main aapki kya madad karu? Apne area ki problem bataye ya kisi complaint ke baare me puche.',
    ),
    'thanks': (
        'Happy to help. Write to me any time.',
        'खुशी हुई मदद करके। कभी भी लिखें।',
        'મદદ કરીને આનંદ થયો. ગમે ત્યારે લખજો.',
        'Madad karke khushi hui. Kabhi bhi likhe.',
    ),
    'about': (
        'I am the automatic helper of **{app}**, not a person. I can:\n'
        '- help you report a problem\n- tell you who has a report now and how long they have had it\n'
        '- show problems and a summary for your area\n- tell you what to do if nobody responds\n'
        'It is free. This is not a government website.',
        'मैं **{app}** का अपने आप चलने वाला सहायक हूं, इंसान नहीं। मैं:\n'
        '- समस्या दर्ज करने में मदद करता हूं\n- बताता हूं कि शिकायत अभी किसके पास है और कितने दिन से\n'
        '- आपके इलाके की समस्याएं और सारांश दिखाता हूं\n- कोई न सुने तो क्या करें, यह बताता हूं\n'
        'यह मुफ्त है। यह सरकारी वेबसाइट नहीं है।',
        'હું **{app}** નો આપોઆપ ચાલતો સહાયક છું, માણસ નથી. હું:\n'
        '- સમસ્યા નોંધાવવામાં મદદ કરું છું\n- ફરિયાદ અત્યારે કોની પાસે છે અને કેટલા દિવસથી, તે જણાવું છું\n'
        '- તમારા વિસ્તારની સમસ્યાઓ અને સારાંશ બતાવું છું\n- કોઈ ન સાંભળે તો શું કરવું તે જણાવું છું\n'
        'આ મફત છે. આ સરકારી વેબસાઈટ નથી.',
        'Main **{app}** ka automatic helper hu, insaan nahi. Main:\n'
        '- problem report karne me madad karta hu\n- batata hu ki report abhi kiske paas hai aur kitne din se\n'
        '- aapke area ki problems aur summary dikhata hu\n- koi na sune to kya kare, ye batata hu\n'
        'Ye free hai. Ye sarkari website nahi hai.',
    ),
    'report_issue': (
        'Reporting takes about a minute. You do not need an account:\n1. Add a photo and say what is wrong\n'
        '2. Put the pin on the right place\n3. Send it and keep the tracking code\n'
        'You can also just tell me the problem here, for example "garbage near the bus stand".',
        'शिकायत दर्ज करने में लगभग एक मिनट लगता है। खाते की ज़रूरत नहीं:\n1. फोटो लगाएं और समस्या लिखें\n'
        '2. नक्शे पर सही जगह पिन लगाएं\n3. भेजें और ट्रैकिंग कोड संभालकर रखें\n'
        'आप मुझे यहीं समस्या बता सकते हैं, जैसे "बस स्टैंड के पास कचरा"।',
        'ફરિયાદ નોંધાવતાં લગભગ એક મિનિટ લાગે છે. ખાતાની જરૂર નથી:\n1. ફોટો ઉમેરો અને સમસ્યા લખો\n'
        '2. નકશા પર સાચી જગ્યાએ પિન મૂકો\n3. મોકલો અને ટ્રેકિંગ કોડ સાચવી રાખો\n'
        'તમે મને અહીં જ સમસ્યા કહી શકો છો, જેમ કે "બસ સ્ટેન્ડ પાસે કચરો".',
        'Report karne me lagbhag ek minute lagta hai. Account zaroori nahi:\n1. Photo lagaye aur problem likhe\n'
        '2. Map par sahi jagah pin lagaye\n3. Bheje aur tracking code sambhal kar rakhe\n'
        'Aap mujhe yahin problem bata sakte hai, jaise "bus stand ke paas kachra".',
    ),
    'danger': (
        '**This can be dangerous. Stay away and keep others away.** If someone is at risk now, call **112**. '
        'This website is not an emergency service.',
        '**यह खतरनाक हो सकता है। दूर रहें और दूसरों को भी दूर रखें।** अभी किसी की जान को खतरा हो तो **112** पर कॉल करें। '
        'यह वेबसाइट आपातकालीन सेवा नहीं है।',
        '**આ જોખમી હોઈ શકે છે. દૂર રહો અને બીજાને પણ દૂર રાખો.** અત્યારે કોઈનો જીવ જોખમમાં હોય તો **112** પર ફોન કરો. '
        'આ વેબસાઈટ ઇમરજન્સી સેવા નથી.',
        '**Ye khatarnak ho sakta hai. Door rahe aur dusro ko bhi door rakhe.** Abhi kisi ki jaan ko khatra ho to **112** par call kare. '
        'Ye website emergency service nahi hai.',
    ),
    'emergency': (
        'For police, ambulance or fire, call **112** now. This website is not an emergency service.',
        'पुलिस, एम्बुलेंस या आग के लिए अभी **112** पर कॉल करें। यह वेबसाइट आपातकालीन सेवा नहीं है।',
        'પોલીસ, એમ્બ્યુલન્સ કે આગ માટે અત્યારે જ **112** પર ફોન કરો. આ વેબસાઈટ ઇમરજન્સી સેવા નથી.',
        'Police, ambulance ya aag ke liye abhi **112** par call kare. Ye website emergency service nahi hai.',
    ),
    'problem': (
        'This sounds like a **{category}** problem. The repair target is {days}.',
        'यह **{category}** की समस्या लगती है। ठीक करने का लक्ष्य {days} है।',
        'આ **{category}** ની સમસ્યા લાગે છે. ઠીક કરવાનો લક્ષ્ય સમય {days} છે.',
        'Ye **{category}** ki problem lagti hai. Theek karne ka target {days} hai.',
    ),
    'problem_nearby': (
        'Open reports of this kind near {place}: {count}. If one of them is yours, support it instead.',
        '{place} के पास ऐसी खुली शिकायतें: {count}। आपकी समस्या उनमें हो तो उसका समर्थन करें।',
        '{place} પાસે આવી ખુલ્લી ફરિયાદો: {count}. તમારી સમસ્યા તેમાં હોય તો તેને સમર્થન આપો.',
        '{place} ke paas aisi khuli reports: {count}. Aapki problem unme ho to use support kare.',
    ),
    'problem_next': (
        'Shall I open the report form? I will copy your words into it.',
        'क्या मैं फॉर्म खोलूं? आपके शब्द उसमें अपने आप आ जाएंगे।',
        'હું ફોર્મ ખોલું? તમારા શબ્દો તેમાં આપોઆપ આવી જશે.',
        'Kya main form kholu? Aapke shabd usme apne aap aa jayenge.',
    ),
    'problem_unclear': (
        'I am sorry to hear that. What kind of problem is it?',
        'यह सुनकर दुख हुआ। यह किस तरह की समस्या है?',
        'આ સાંભળીને દુઃખ થયું. આ કયા પ્રકારની સમસ્યા છે?',
        'Ye sunkar dukh hua. Ye kis tarah ki problem hai?',
    ),
    'form_ready': (
        'Good. Press the button: the form opens with your words in it. Check them, add a photo and the place.',
        'ठीक है। बटन दबाएं: फॉर्म आपके शब्दों के साथ खुलेगा। जांच लें, फोटो और जगह जोड़ें।',
        'સરસ. બટન દબાવો: ફોર્મ તમારા શબ્દો સાથે ખૂલશે. ચકાસી લો, ફોટો અને જગ્યા ઉમેરો.',
        'Theek hai. Button dabaye: form aapke shabdo ke saath khulega. Check kare, photo aur jagah jode.',
    ),
    'no_thanks': (
        'No problem. What else can I do for you?',
        'कोई बात नहीं। और क्या मदद करूं?',
        'કંઈ વાંધો નહીં. બીજી શું મદદ કરું?',
        'Koi baat nahi. Aur kya madad karu?',
    ),
    'my_issues_guest': (
        'Please sign in to see the reports in your account. Reported without an account? '
        'Open "Track a report" on the same phone or computer, or send me your code (CP-...).',
        'अपने खाते की शिकायतें देखने के लिए साइन इन करें। बिना खाते के दर्ज की थी? '
        'उसी फोन या कंप्यूटर पर "शिकायत ट्रैक करें" खोलें, या मुझे अपना कोड (CP-...) भेजें।',
        'તમારા ખાતાની ફરિયાદો જોવા સાઇન ઇન કરો. ખાતા વગર નોંધાવી હતી? '
        'એ જ ફોન કે કમ્પ્યુટર પર "ફરિયાદ ટ્રેક કરો" ખોલો, અથવા મને તમારો કોડ (CP-...) મોકલો.',
        'Apne account ki reports dekhne ke liye sign in kare. Bina account ke report ki thi? '
        'Usi phone ya computer par "Report track kare" khole, ya mujhe apna code (CP-...) bheje.',
    ),
    'my_issues_none': (
        'You have not reported anything from this account yet.',
        'आपने इस खाते से अभी तक कोई शिकायत दर्ज नहीं की है।',
        'તમે આ ખાતામાંથી હજુ સુધી કોઈ ફરિયાદ નોંધાવી નથી.',
        'Aapne is account se abhi tak koi report nahi ki hai.',
    ),
    'my_issues': (
        'You have reported {total} ({breakdown}). The latest:',
        'आपने {total} शिकायतें दर्ज की हैं ({breakdown})। सबसे नई:',
        'તમે {total} ફરિયાદ નોંધાવી છે ({breakdown}). સૌથી નવી:',
        'Aapne {total} reports ki hai ({breakdown}). Sabse nayi:',
    ),
    'track_code': (
        'Every report has a code like CP-ABCD2345. You see it after reporting and on the issue page. '
        'Send me the code here and I will tell you where it stands. '
        'Reports made without an account are also listed under "Track a report" on the same device.',
        'हर शिकायत का एक कोड होता है, जैसे CP-ABCD2345। यह दर्ज करने के बाद और शिकायत के पेज पर दिखता है। '
        'कोड मुझे यहां भेजें, मैं बताऊंगा कि वह कहां तक पहुंची। '
        'बिना खाते की शिकायतें उसी फोन या कंप्यूटर पर "शिकायत ट्रैक करें" में भी मिलती हैं।',
        'દરેક ફરિયાદનો એક કોડ હોય છે, જેમ કે CP-ABCD2345. તે નોંધાવ્યા પછી અને ફરિયાદના પેજ પર દેખાય છે. '
        'કોડ મને અહીં મોકલો, હું જણાવીશ કે તે ક્યાં સુધી પહોંચી. '
        'ખાતા વગરની ફરિયાદો એ જ ફોન કે કમ્પ્યુટર પર "ફરિયાદ ટ્રેક કરો" માં પણ મળે છે.',
        'Har report ka ek code hota hai, jaise CP-ABCD2345. Ye report karne ke baad aur issue ke page par dikhta hai. '
        'Code mujhe yahan bheje, main bataunga ki wo kahan tak pahuchi. '
        'Bina account ki reports usi phone ya computer par "Report track kare" me bhi milti hai.',
    ),
    'code_unknown': (
        'I cannot find a report with the code {code}. Please check it: codes never contain 0, 1, O, I or L.',
        '{code} कोड की कोई शिकायत नहीं मिली। कृपया जांच लें: कोड में 0, 1, O, I या L कभी नहीं होते।',
        '{code} કોડની કોઈ ફરિયાદ મળી નથી. કૃપા કરીને ચકાસો: કોડમાં 0, 1, O, I કે L ક્યારેય હોતા નથી.',
        '{code} code ki koi report nahi mili. Please check kare: code me 0, 1, O, I ya L kabhi nahi hote.',
    ),
    'issue_status': (
        '**{title}** ({code})\n- Status: {status}\n- Reported: {days} ago',
        '**{title}** ({code})\n- स्थिति: {status}\n- दर्ज हुए: {days}',
        '**{title}** ({code})\n- સ્થિતિ: {status}\n- નોંધાયાને: {days}',
        '**{title}** ({code})\n- Status: {status}\n- Report hue: {days}',
    ),
    'holder': (
        '- Now with: {holder}, for {days}',
        '- अभी इनके पास: {holder} (समय: {days})',
        '- અત્યારે આમની પાસે: {holder} (સમય: {days})',
        '- Abhi inke paas: {holder} (time: {days})',
    ),
    'holder_none': (
        '- No office has taken it in this app yet',
        '- इस ऐप में अभी किसी दफ्तर ने इसे नहीं लिया है',
        '- આ ઍપમાં હજુ કોઈ કચેરીએ તે લીધી નથી',
        '- Is app me abhi kisi office ne ise nahi liya hai',
    ),
    'holder_told': (
        '- The reporter says they told: {holder}, {days} ago',
        '- शिकायत करने वाले के अनुसार इन्हें बताया: {holder} (समय हुआ: {days})',
        '- ફરિયાદ કરનારના કહેવા મુજબ આમને જણાવ્યું: {holder} (સમય થયો: {days})',
        '- Report karne wale ke anusar inhe bataya: {holder} (time hua: {days})',
    ),
    'target_left': ('- Target: {days} left', '- लक्ष्य: {days} बाकी', '- લક્ષ્ય: {days} બાકી', '- Target: {days} baaki'),
    'target_late': (
        '- Target passed {days} ago', '- लक्ष्य निकल गया, देरी: {days}',
        '- લક્ષ્ય વીતી ગયો, મોડું: {days}', '- Target nikal gaya, deri: {days}',
    ),
    'queue': (
        '- Place in their work queue: {position} of {total}',
        '- काम की कतार में स्थान: {total} में से {position}',
        '- કામની કતારમાં ક્રમ: {total} માંથી {position}',
        '- Kaam ki line me number: {total} me se {position}',
    ),
    'delay': (
        '- They expect to finish by {date}. Reason: {reason}',
        '- उनके अनुसार {date} तक होगा। कारण: {reason}',
        '- તેમના કહેવા મુજબ {date} સુધીમાં થશે. કારણ: {reason}',
        '- Unke anusar {date} tak hoga. Karan: {reason}',
    ),
    'check_repair': (
        '**Theek hua?** If you reported or support it, please open it and say whether it is really fixed.',
        '**ठीक हुआ?** आपने इसे दर्ज किया या समर्थन दिया है तो इसे खोलकर बताएं कि सच में ठीक हुआ या नहीं।',
        '**ઠીક થયું?** તમે આ નોંધાવી હોય કે સમર્થન આપ્યું હોય તો ખોલીને જણાવો કે ખરેખર ઠીક થયું છે કે નહીં.',
        '**Theek hua?** Aapne ise report ya support kiya hai to kholkar bataye ki sach me theek hua ya nahi.',
    ),
    'nearby': (
        '{count} open near {place}. The most supported:',
        '{place} के पास खुली समस्याएं: {count}। सबसे ज़्यादा समर्थन वाली:',
        '{place} પાસે ખુલ્લી સમસ્યાઓ: {count}. સૌથી વધુ સમર્થનવાળી:',
        '{place} ke paas khuli problems: {count}. Sabse zyada support wali:',
    ),
    'nearby_none': (
        'I found no open reports near {place}. If you know a problem there, you can be the first to report it.',
        '{place} के पास कोई खुली शिकायत नहीं मिली। वहां कोई समस्या हो तो आप सबसे पहले दर्ज कर सकते हैं।',
        '{place} પાસે કોઈ ખુલ્લી ફરિયાદ મળી નથી. ત્યાં કોઈ સમસ્યા હોય તો તમે સૌથી પહેલાં નોંધાવી શકો છો.',
        '{place} ke paas koi khuli report nahi mili. Wahan koi problem ho to aap sabse pehle report kar sakte hai.',
    ),
    'which_place': (
        'Which place? Write the name of your town, village or area.',
        'कौन सी जगह? अपने शहर, गांव या इलाके का नाम लिखें।',
        'કઈ જગ્યા? તમારા શહેર, ગામ કે વિસ્તારનું નામ લખો.',
        'Kaun si jagah? Apne sheher, gaon ya area ka naam likhe.',
    ),
    'summary': (
        '**{place}: summary**\n- Not fixed yet: {open}\n- Fixed and confirmed by a citizen: {confirmed}\n- New in the last 30 days: {fresh}',
        '**{place}: सारांश**\n- अभी ठीक नहीं हुईं: {open}\n- ठीक हुईं, नागरिक ने पुष्टि की: {confirmed}\n- पिछले 30 दिनों में नई: {fresh}',
        '**{place}: સારાંશ**\n- હજુ ઠીક થઈ નથી: {open}\n- ઠીક થઈ, નાગરિકે ખાતરી કરી: {confirmed}\n- છેલ્લા 30 દિવસમાં નવી: {fresh}',
        '**{place}: summary**\n- Abhi theek nahi hui: {open}\n- Theek hui, citizen ne confirm kiya: {confirmed}\n- Pichle 30 din me nayi: {fresh}',
    ),
    'summary_top': (
        '- Most common open problem: {category} ({count})', '- सबसे ज़्यादा खुली समस्या: {category} ({count})',
        '- સૌથી વધુ ખુલ્લી સમસ્યા: {category} ({count})', '- Sabse zyada khuli problem: {category} ({count})',
    ),
    'summary_oldest': (
        '- Waiting longest: {title}, {days} ({code})', '- सबसे लंबा इंतज़ार: {title}, {days} ({code})',
        '- સૌથી લાંબી રાહ: {title}, {days} ({code})', '- Sabse lamba intezaar: {title}, {days} ({code})',
    ),
    'india': ('All of India', 'पूरा भारत', 'આખું ભારત', 'Poora India'),
    'my_area': ('your area', 'आपके इलाके', 'તમારા વિસ્તાર', 'aapke area'),
    'time_one': (
        'The repair target for **{category}** is {days}, counted from when the contractor or city team gets it. '
        'It is a target, not a promise. If it passes, everyone can see it is late.',
        '**{category}** ठीक करने का लक्ष्य {days} है, ठेकेदार या शहर की टीम को मिलने के दिन से। '
        'यह लक्ष्य है, वादा नहीं। समय निकल जाए तो सबको दिखता है कि देरी हुई।',
        '**{category}** ઠીક કરવાનો લક્ષ્ય સમય {days} છે, કોન્ટ્રાક્ટર કે શહેરની ટીમને મળે ત્યારથી. '
        'આ લક્ષ્ય છે, વચન નથી. સમય વીતી જાય તો બધાને દેખાય છે કે મોડું થયું.',
        '**{category}** theek karne ka target {days} hai, contractor ya city team ko milne ke din se. '
        'Ye target hai, vaada nahi. Time nikal jaye to sabko dikhta hai ki deri hui.',
    ),
    'time_all': (
        'Repair targets, counted from when the contractor or city team gets the issue:\n{lines}\n'
        'These are targets, not promises. Send me a code (CP-...) and I will check a real report.',
        'ठीक करने का लक्ष्य, ठेकेदार या शहर की टीम को मिलने के दिन से:\n{lines}\n'
        'ये लक्ष्य हैं, वादे नहीं। कोड (CP-...) भेजें तो मैं असली शिकायत देखकर बताऊंगा।',
        'ઠીક કરવાનો લક્ષ્ય સમય, કોન્ટ્રાક્ટર કે શહેરની ટીમને મળે ત્યારથી:\n{lines}\n'
        'આ લક્ષ્ય છે, વચન નથી. કોડ (CP-...) મોકલો તો હું સાચી ફરિયાદ જોઈને જણાવીશ.',
        'Theek karne ka target, contractor ya city team ko milne ke din se:\n{lines}\n'
        'Ye target hai, vaade nahi. Code (CP-...) bheje to main asli report dekhkar bataunga.',
    ),
    'routing': (
        'For **{category}** in {city} it is usually the **{department}**, {authority}. '
        'Taken from {source}, checked {checked}. An official still decides who gets the work.',
        '{city} में **{category}** के लिए आम तौर पर **{department}**, {authority} जिम्मेदार है। '
        'स्रोत: {source}, जांच की तारीख {checked}। काम किसे मिलेगा, यह अधिकारी तय करते हैं।',
        '{city} માં **{category}** માટે સામાન્ય રીતે **{department}**, {authority} જવાબદાર છે. '
        'સ્રોત: {source}, ચકાસ્યાની તારીખ {checked}. કામ કોને મળશે તે અધિકારી નક્કી કરે છે.',
        '{city} me **{category}** ke liye aam taur par **{department}**, {authority} zimmedar hai. '
        'Source: {source}, check ki tarikh {checked}. Kaam kise milega, ye officer tay karte hai.',
    ),
    'routing_which': (
        'Which kind of problem do you mean?', 'आप किस तरह की समस्या की बात कर रहे हैं?',
        'તમે કયા પ્રકારની સમસ્યાની વાત કરો છો?', 'Aap kis tarah ki problem ki baat kar rahe hai?',
    ),
    'routing_unknown': (
        'I only have a checked department list for Gandhinagar and Ahmedabad, so I will not guess for other places. '
        'Usually the municipality looks after a town and the gram panchayat after a village. '
        'You can report without knowing the department.',
        'मेरे पास जांची हुई विभाग सूची सिर्फ गांधीनगर और अहमदाबाद की है, इसलिए दूसरी जगह का अंदाज़ा नहीं लगाऊंगा। '
        'आम तौर पर शहर में नगरपालिका और गांव में ग्राम पंचायत जिम्मेदार होती है। '
        'विभाग पता न हो तो भी शिकायत दर्ज कर सकते हैं।',
        'મારી પાસે ચકાસેલી વિભાગ યાદી ફક્ત ગાંધીનગર અને અમદાવાદની છે, એટલે બીજી જગ્યાનો અંદાજ નહીં લગાવું. '
        'સામાન્ય રીતે શહેરમાં નગરપાલિકા અને ગામમાં ગ્રામ પંચાયત જવાબદાર હોય છે. '
        'વિભાગ ખબર ન હોય તો પણ ફરિયાદ નોંધાવી શકાય છે.',
        'Mere paas check ki hui department list sirf Gandhinagar aur Ahmedabad ki hai, isliye dusri jagah ka andaza nahi lagaunga. '
        'Aam taur par sheher me nagarpalika aur gaon me gram panchayat zimmedar hoti hai. '
        'Department pata na ho to bhi report kar sakte hai.',
    ),
    'no_response': (
        'That is frustrating. What you can do:\n1. Open the issue: it shows who has it and since when\n'
        '2. Share it, so neighbours support it. More supporters move it up among equal jobs\n'
        '3. Told an office yourself? Write that on the issue, so the waiting time is public\n'
        '4. Sign in and create a complaint letter on the issue page, in Gujarati, Hindi or English\n'
        'Send me the code (CP-...) and I will tell you where it is stuck.',
        'यह परेशान करने वाली बात है। आप यह कर सकते हैं:\n1. शिकायत खोलें: वहां दिखता है कि किसके पास है और कब से\n'
        '2. उसे शेयर करें ताकि पड़ोसी समर्थन दें। बराबर के कामों में ज़्यादा समर्थन वाला काम आगे आता है\n'
        '3. खुद किसी दफ्तर को बताया है? शिकायत पर लिखें, ताकि इंतज़ार सबको दिखे\n'
        '4. साइन इन करके शिकायत के पेज पर गुजराती, हिंदी या अंग्रेज़ी में पत्र बनाएं\n'
        'कोड (CP-...) भेजें, मैं बताऊंगा कि कहां अटकी है।',
        'આ ખરેખર હેરાન કરનારું છે. તમે આ કરી શકો છો:\n1. ફરિયાદ ખોલો: ત્યાં દેખાય છે કે કોની પાસે છે અને ક્યારથી\n'
        '2. તેને શેર કરો જેથી પડોશીઓ સમર્થન આપે. સરખાં કામોમાં વધુ સમર્થનવાળું કામ આગળ આવે છે\n'
        '3. જાતે કોઈ કચેરીને જણાવ્યું છે? ફરિયાદ પર લખો, જેથી રાહ બધાને દેખાય\n'
        '4. સાઇન ઇન કરીને ફરિયાદના પેજ પર ગુજરાતી, હિન્દી કે અંગ્રેજીમાં પત્ર બનાવો\n'
        'કોડ (CP-...) મોકલો, હું જણાવીશ કે ક્યાં અટકી છે.',
        'Ye pareshan karne wali baat hai. Aap ye kar sakte hai:\n1. Report khole: wahan dikhta hai ki kiske paas hai aur kab se\n'
        '2. Use share kare taaki padosi support de. Barabar ke kaamo me zyada support wala kaam aage aata hai\n'
        '3. Khud kisi office ko bataya hai? Report par likhe, taaki intezaar sabko dikhe\n'
        '4. Sign in karke report ke page par Gujarati, Hindi ya English me letter banaye\n'
        'Code (CP-...) bheje, main bataunga ki kahan atki hai.',
    ),
    'verify_fix': (
        'A repair only counts when the reporter agrees. If it says fixed but it is not:\n'
        '1. Open the issue\n2. Press "Nahi, abhi nahi" (No, not yet) and add a photo\n'
        'It opens again and goes back to whoever did the repair. The reporter and supporters can do this. '
        'Already closed? Then make a new report.',
        'मरम्मत तभी मानी जाती है जब शिकायत करने वाला हां कहे। ठीक दिखा रहा है पर हुआ नहीं:\n'
        '1. शिकायत खोलें\n2. "Nahi, abhi nahi" (नहीं, अभी नहीं) दबाएं और फोटो लगाएं\n'
        'वह फिर खुल जाएगी और जिसने मरम्मत की थी उसके पास लौटेगी। शिकायत करने वाला और समर्थक यह कर सकते हैं। '
        'पहले ही बंद हो गई है? तो नई शिकायत दर्ज करें।',
        'ફરિયાદ કરનાર હા કહે ત્યારે જ સમારકામ ગણાય છે. ઠીક બતાવે છે પણ થયું નથી:\n'
        '1. ફરિયાદ ખોલો\n2. "Nahi, abhi nahi" (ના, હજુ નહીં) દબાવો અને ફોટો ઉમેરો\n'
        'તે ફરી ખૂલશે અને જેણે સમારકામ કર્યું તેની પાસે પાછી જશે. ફરિયાદ કરનાર અને સમર્થકો આ કરી શકે છે. '
        'પહેલેથી બંધ થઈ ગઈ છે? તો નવી ફરિયાદ નોંધાવો.',
        'Repair tabhi maani jaati hai jab report karne wala haan kahe. Theek dikha raha hai par hua nahi:\n'
        '1. Report khole\n2. "Nahi, abhi nahi" dabaye aur photo lagaye\n'
        'Wo phir khul jayegi aur jisne repair ki thi uske paas lautegi. Report karne wala aur supporters ye kar sakte hai. '
        'Pehle hi band ho gayi hai? To nayi report kare.',
    ),
    'support_issue': (
        'Open the issue and press Support (you need to sign in). You then get updates and can check the repair. '
        'One issue with many supporters is stronger than many copies: among equal jobs it goes first.',
        'शिकायत खोलें और Support दबाएं (साइन इन करना होगा)। फिर आपको खबर मिलेगी और आप मरम्मत जांच सकेंगे। '
        'कई अलग शिकायतों से एक शिकायत पर ज़्यादा समर्थन बेहतर है: बराबर के कामों में वह पहले आती है।',
        'ફરિયાદ ખોલો અને Support દબાવો (સાઇન ઇન કરવું પડશે). પછી તમને ખબર મળશે અને તમે સમારકામ ચકાસી શકશો. '
        'ઘણી અલગ ફરિયાદો કરતાં એક ફરિયાદ પર વધુ સમર્થન સારું: સરખાં કામોમાં તે પહેલાં આવે છે.',
        'Report khole aur Support dabaye (sign in karna hoga). Phir aapko update milega aur aap repair check kar sakenge. '
        'Kai alag reports se ek report par zyada support behtar hai: barabar ke kaamo me wo pehle aati hai.',
    ),
    'how_it_works': (
        'After you report:\n1. Everyone nearby can see it, and you get a tracking code\n'
        '2. The ward representative passes it to the municipal or panchayat officer\n'
        '3. The officer gives it to a contractor or city team\n4. They repair it and add a photo\n'
        '5. You check. Only your yes closes it\nEvery step shows who had it and for how long. '
        'If no official uses the app in your area yet, you can write down whom you told.',
        'शिकायत के बाद:\n1. आसपास के सब लोग उसे देख सकते हैं और आपको ट्रैकिंग कोड मिलता है\n'
        '2. वार्ड प्रतिनिधि उसे नगरपालिका या पंचायत अधिकारी को भेजते हैं\n'
        '3. अधिकारी उसे ठेकेदार या शहर की टीम को देते हैं\n4. वे ठीक करके फोटो लगाते हैं\n'
        '5. आप जांचते हैं। आपकी हां से ही वह बंद होती है\nहर कदम पर दिखता है कि किसके पास कितने दिन रही। '
        'आपके इलाके में कोई अधिकारी अभी ऐप पर नहीं है तो आप लिख सकते हैं कि आपने किसे बताया।',
        'ફરિયાદ પછી:\n1. આસપાસના બધા તેને જોઈ શકે છે અને તમને ટ્રેકિંગ કોડ મળે છે\n'
        '2. વોર્ડ પ્રતિનિધિ તેને નગરપાલિકા કે પંચાયત અધિકારીને મોકલે છે\n'
        '3. અધિકારી તેને કોન્ટ્રાક્ટર કે શહેરની ટીમને આપે છે\n4. તેઓ ઠીક કરીને ફોટો મૂકે છે\n'
        '5. તમે ચકાસો છો. તમારી હાથી જ તે બંધ થાય છે\nદરેક પગલે દેખાય છે કે કોની પાસે કેટલા દિવસ રહી. '
        'તમારા વિસ્તારમાં હજુ કોઈ અધિકારી ઍપ પર નથી તો તમે કોને જણાવ્યું તે લખી શકો છો.',
        'Report ke baad:\n1. Aas paas ke sab log use dekh sakte hai aur aapko tracking code milta hai\n'
        '2. Ward representative use nagarpalika ya panchayat officer ko bhejte hai\n'
        '3. Officer use contractor ya city team ko dete hai\n4. Wo theek karke photo lagate hai\n'
        '5. Aap check karte hai. Aapki haan se hi wo band hoti hai\nHar step par dikhta hai ki kiske paas kitne din rahi. '
        'Aapke area me koi officer abhi app par nahi hai to aap likh sakte hai ki aapne kise bataya.',
    ),
    'records': (
        'I do not judge people, but the numbers are public. {place}, right now: {waiting} waiting with an office, {late} past the target. '
        'The records page shows how long each step, person and organisation takes. '
        'Averages appear only after {enough} finished jobs, to be fair.',
        'मैं किसी को सही या गलत नहीं ठहराता, पर आंकड़े सबके सामने हैं। {place}, अभी: {waiting} किसी दफ्तर के पास, {late} लक्ष्य से देर। '
        'रिकॉर्ड पेज पर दिखता है कि हर कदम, व्यक्ति और संस्था कितना समय लेते हैं। '
        'औसत {enough} काम पूरे होने के बाद ही दिखता है, ताकि न्याय हो।',
        'હું કોઈને સાચા કે ખોટા ઠરાવતો નથી, પણ આંકડા સૌની સામે છે. {place}, અત્યારે: {waiting} કોઈ કચેરી પાસે, {late} લક્ષ્ય કરતાં મોડી. '
        'રેકોર્ડ પેજ પર દેખાય છે કે દરેક પગલું, વ્યક્તિ અને સંસ્થા કેટલો સમય લે છે. '
        'સરેરાશ {enough} કામ પૂરાં થયા પછી જ દેખાય છે, જેથી ન્યાય થાય.',
        'Main kisi ko sahi ya galat nahi thehrata, par numbers sabke saamne hai. {place}, abhi: {waiting} kisi office ke paas, {late} target se late. '
        'Records page par dikhta hai ki har step, vyakti aur sanstha kitna time lete hai. '
        'Average {enough} kaam poore hone ke baad hi dikhta hai, taaki fair rahe.',
    ),
    'privacy': (
        'You can report without an account, and then no name is asked. With an account, others see only your first name '
        'and the first letter of your last name. Your email and phone number are never public. '
        'The report, its photos and the pin are public, so keep faces and house numbers out of photos.',
        'आप बिना खाते के शिकायत कर सकते हैं, तब नाम नहीं पूछा जाता। खाते के साथ दूसरों को सिर्फ आपका पहला नाम '
        'और उपनाम का पहला अक्षर दिखता है। ईमेल और फोन नंबर कभी सार्वजनिक नहीं होते। '
        'शिकायत, फोटो और पिन सबको दिखते हैं, इसलिए फोटो में चेहरे और घर का नंबर न रखें।',
        'તમે ખાતા વગર ફરિયાદ કરી શકો છો, ત્યારે નામ પૂછાતું નથી. ખાતા સાથે બીજાને ફક્ત તમારું પહેલું નામ '
        'અને અટકનો પહેલો અક્ષર દેખાય છે. ઈમેલ અને ફોન નંબર ક્યારેય જાહેર થતા નથી. '
        'ફરિયાદ, ફોટા અને પિન બધાને દેખાય છે, એટલે ફોટામાં ચહેરા અને ઘર નંબર ન રાખો.',
        'Aap bina account ke report kar sakte hai, tab naam nahi pucha jata. Account ke saath dusro ko sirf aapka pehla naam '
        'aur surname ka pehla akshar dikhta hai. Email aur phone number kabhi public nahi hote. '
        'Report, photo aur pin sabko dikhte hai, isliye photo me chehre aur ghar ka number na rakhe.',
    ),
    'account': (
        'You do not need an account to report. With one you can support issues, comment and get updates. '
        'Forgot your password? Use "Reset password". You can change your password, profile and emails in Settings.',
        'शिकायत के लिए खाता ज़रूरी नहीं है। खाते से आप समर्थन, टिप्पणी और खबर पा सकते हैं। '
        'पासवर्ड भूल गए? "पासवर्ड बदलें" दबाएं। पासवर्ड, प्रोफाइल और ईमेल सेटिंग्स में बदल सकते हैं।',
        'ફરિયાદ માટે ખાતું જરૂરી નથી. ખાતાથી તમે સમર્થન, ટિપ્પણી અને ખબર મેળવી શકો છો. '
        'પાસવર્ડ ભૂલી ગયા? "પાસવર્ડ બદલો" દબાવો. પાસવર્ડ, પ્રોફાઇલ અને ઈમેલ સેટિંગ્સમાં બદલી શકો છો.',
        'Report ke liye account zaroori nahi hai. Account se aap support, comment aur updates pa sakte hai. '
        'Password bhul gaye? "Password reset kare" dabaye. Password, profile aur email Settings me badal sakte hai.',
    ),
    'officials': (
        'Welcome! Create a normal account first, then press "Ask to join" and tell us where you work. The site administrator '
        'checks it and gives you the right access: ward representative, officer or contractor. You get your own page with the work waiting for you.',
        'स्वागत है! पहले एक साधारण खाता बनाएं, फिर "जुड़ने का अनुरोध करें" दबाकर बताएं कि आप कहां काम करते हैं। '
        'साइट एडमिन इसे जांचकर सही अनुमति देते हैं: '
        'वार्ड प्रतिनिधि, अधिकारी या ठेकेदार। आपको अपना पेज मिलता है जिसमें आपका बाकी काम दिखता है।',
        'સ્વાગત છે! પહેલાં સામાન્ય ખાતું બનાવો, પછી "જોડાવા વિનંતી કરો" દબાવીને જણાવો કે તમે ક્યાં કામ કરો છો. '
        'સાઇટ એડમિન તે ચકાસીને યોગ્ય પરવાનગી આપે છે: '
        'વોર્ડ પ્રતિનિધિ, અધિકારી કે કોન્ટ્રાક્ટર. તમને પોતાનું પેજ મળે છે જેમાં તમારું બાકી કામ દેખાય છે.',
        'Swagat hai! Pehle ek normal account banaye, phir "Join request bheje" dabakar bataye ki aap kaha kaam karte hai. '
        'Site admin ise check karke sahi access dete hai: '
        'ward representative, officer ya contractor. Aapko apna page milta hai jisme aapka baaki kaam dikhta hai.',
    ),
    'off_topic': (
        'I only know about local problems like roads, garbage, water and street lights. What can I do for your area?',
        'मैं सिर्फ सड़क, कचरा, पानी और स्ट्रीट लाइट जैसी स्थानीय समस्याओं के बारे में जानता हूं। आपके इलाके के लिए क्या करूं?',
        'હું ફક્ત રસ્તા, કચરો, પાણી અને સ્ટ્રીટ લાઈટ જેવી સ્થાનિક સમસ્યાઓ વિશે જાણું છું. તમારા વિસ્તાર માટે શું કરું?',
        'Main sirf sadak, kachra, paani aur street light jaisi local problems ke baare me jaanta hu. Aapke area ke liye kya karu?',
    ),
    'unsure': (
        'I am not sure I understood. Did you mean one of these? You can also say it in other words.',
        'मैं ठीक से समझ नहीं पाया। क्या आप इनमें से कुछ पूछ रहे हैं? आप दूसरे शब्दों में भी लिख सकते हैं।',
        'હું બરાબર સમજી શક્યો નહીં. શું તમે આમાંથી કંઈ પૂછો છો? તમે બીજા શબ્દોમાં પણ લખી શકો છો.',
        'Main theek se samajh nahi paya. Kya aap inme se kuch puch rahe hai? Aap dusre shabdo me bhi likh sakte hai.',
    ),
}
