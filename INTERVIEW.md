# Interview guide (Hinglish)

## Ek minute mein project

India mein ab AI se bane ads par label aur metadata chahiye. Problem yeh hai ki designer file export kare, crop kare ya WhatsApp par bheje, to metadata ud jaata hai aur label chhota ho jaata hai ya kat jaata hai. AdLabel Guard teen kaam karta hai: ad par English aur Hindi label lagata hai, uska signed record rakhta hai, aur live hone se pehle check karta hai ki label padha ja sakta hai ya nahi.

Sabse interesting baat: metadata kho jaaye tab bhi picture se hi record mil jaata hai. Numbers README mein hain, aur har number `results/` ki file se aata hai.

## Kaise kaam karta hai

1. **Sign.** Tool picture mein khaali jagah dhoondhta hai, wahan label lagata hai. Phir record banata hai: kaunsa part AI hai, kaunsa tool, kisne approve kiya. Record is computer ki key se sign hota hai. File ke andar C2PA metadata jaata hai, jisme sirf record ka id aur hash hai.
2. **Check, label.** Humein pata hai label mein kya likha hai. Isliye tool expected letters ko pixels par rakh kar match karta hai. Phir chaar cheezein naapta hai: letter ki height, contrast, kitna hissa frame ke andar hai, aur har hissa kitna saaf dikhta hai.
3. **Check, metadata.** C2PA valid hai? Record ka signature sahi hai? File ka hash receipt se match karta hai? Teeno haan hone chahiye.
4. **Check, fingerprint.** Metadata nahi mila to SIFT features se candidate record dhoondhte hain, geometry fit karte hain, phir dono pictures ko block by block compare karte hain.
5. **Rules.** Har rule ke saath official link, date aur clause hai. Jo cheez machine decide nahi kar sakti, wahan tool bolta hai "a person must decide".

## Paanch sabse mushkil decisions

1. **"Compliant" kabhi nahi bolna.** Label chahiye ya nahi, yeh "material influence" par depend karta hai. Yeh pixel mein nahi dikhta. Galat bharosa dena sabse bada risk tha.
2. **Perceptual hash ki jagah local features.** Published benchmark mein PDQ hash 70% crop par 0% recall deta hai. Local features crop mein bhi bachte hain. Cost: thoda slow aur record thoda bada.
3. **Lookalike ads ko alag karna.** Same brand ke do ads mein logo, button aur layout same hote hain. Isliye do extra rules lagaye: match ya to original ke andar ho ya original ko poora cover kare, aur blocks ka bada hissa agree kare.
4. **C2PA ke upar apni receipt.** C2PA padding bytes ko sign nahi karta. Wahan ek byte badlo to bhi "trusted" aata hai. Yeh C2PA ka bug nahi hai, design hai. Par humara promise "har edit reject" tha, isliye poori file ka signed hash rakha.
5. **Size ka rule.** IT Rules mein koi number nahi hai. ASCI ke disclaimer rule mein 1080 line par 26 pixel hai. Humne wahi proportion har format par lagaya, aur saaf likha ki yeh humari reading hai, kanoon nahi.

## Gyarah sawaal jo interviewer poochega

**1. Rule ke hisaab se label lagana kiski duty hai?**
IT Rules 2026 mein duty intermediary ki hai, yaani platform aur tool ki. ASCI guidelines advertiser par lagti hain. Agency ko dono dekhne padte hain, kyunki upload par platform poochega.

**2. Agar metadata har export mein ud jaata hai to C2PA ka fayda kya?**
Original file bhejne par yeh pakka proof hai. Export ke baad fingerprint se record milta hai aur `fix` file ko dobara sign kar deta hai.

**3. Checker ne apne hi banaye label ko check kiya. Yeh circular nahi hai?**
Thoda risk hai. Isliye defects construction se plant kiye, checker ko position nahi batayi, aur tuning ke seeds alag rakhe. Phir bhi yeh sirf humare typeface aur wording ka test hai. README mein yeh limit likhi hai.

**4. Fingerprint pehli baar held-out test mein fail kyun hua?**
Development mein maine ek record wale index par test kiya tha, to competition hi nahi tha. 200 records ke saath sabse strong features label ke letters nikle, aur label record mein hota hi nahi. Isliye sahi record ko vote kam mile. Fix: har strength ke features vote karte hain, aur jo feature ek hi record se saaf match kare uska vote zyada ginta hai. Seekh: development test ki shape asli test jaisi honi chahiye.

**5. Wrong match kitne records tak safe hai?**
Humne 200 records par naapa. Lakhon records par dobara naapna padega, aur shayad approximate search chahiye hoga.

**6. Koi jaan boojh kar label hata de to?**
Fingerprint record dhoondh lega aur checker bolega label nahi hai. Par koi picture ko kaafi badal de to match toot sakta hai. Yeh galti pakadne ka tool hai, attacker se ladne ka nahi.

**7. Kaise prove kiya ki kuch upload nahi hota?**
Teen observers: Python audit hook, OS ki connection table, aur ek canary server. Phir do asli leak chalaye, taaki pata chale observers sach mein pakadte hain. Unme se ek C2PA library ka default behaviour tha, jo file mein likhe URL ko fetch karta hai.

**8. Hindi text mein kya dikkat aayi?**
Hindi mein letters judte hain aur matra ki jagah badalti hai. "AI निर्मित" jaisi mixed line toot rahi thi, kyunki shaping engine ne script pehle letter se guess ki. Har script ka run alag shape karne se theek hua. Ab iska test hai.

**9. Data synthetic hai, to result par bharosa kyun?**
Yeh har step ka controlled comparison hai, market ka estimate nahi. Asli photos par number alag ho sakte hain. Agla kaam wahi hoga: licensed photos aur asli platform uploads.

**10. Real agency mein daalne se pehle kya karoge?**
Shared record store, asli signing certificate, trusted timestamp, OCR taaki dusre tools ke label bhi padhe jaayein, aur ek vakil se rules file ka review.

**11. Linux par ek number alag kyun aaya?**
Review mein poora run Linux par dobara chala. Chhe mein se paanch result files bilkul same nikli. Survival wali file mein ek picture ka farq tha: Windows par 200 mein se 192 mile, Linux par 191. Wajah: tool pehle votes se 6 candidate records chunta hai, aur sirf unhi ko geometry se check karta hai. Us picture ka apna record Linux par 7ve number par aaya, isliye check hi nahi hua. Seedha check karo to match ho jaata hai. Shortlist bada nahi kiya, kyunki settings numbers dekhne se pehle fix hui thi. Result dekh kar setting badalna test ko kharab karta hai. Farq README mein saaf likha hai.

## Demo mein live badalne wali teen cheezein

1. **Contrast limit.** `adlabel/data/rules-india.toml` mein `min_contrast` ko 4.5 se 20 karo, phir `adlabel check` chalao. Label turant fail hoga.
2. **Label ki wording.** `adlabel/label.py` ke `WORDING` mein "Created using AI" ko "Made with AI" karo. Phir `adlabel sign` aur `adlabel check` dobara chalao.
3. **Naya stress step.** `adlabel/stress.py` ke `IMAGE_STEPS` mein ek line daalo: `"crop_50": ("Centre crop, 50%", _picture(lambda im: _crop(im, .25, .25, .5, .5))),`. Phir `adlabel stress demo/ad.labelled.png` chalao. Record LOST aayega, kyunki 50% crop mein original ka sirf ek chauthai bachta hai aur hamari limit 30% hai.
