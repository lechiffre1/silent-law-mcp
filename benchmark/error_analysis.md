## Error Analysis

### Failure Volumes
- MCP VALID on void (dangerous misses): **10**
- MCP VOID on valid (over-triggers): **8**
- Vanilla VALID on void (dangerous misses): **37**
- Vanilla VOID on valid (over-triggers): **0**

### MCP Dangerous Miss Clusters (VALID on void)
- topic `payment`: 4
- topic `warranty`: 4
- topic `delivery`: 1
- topic `liability`: 1
- topic `retentionOfTitle`: 1

### MCP Over-trigger Clusters (VOID on valid)
- topic `warranty`: 5
- topic `conclusionOfContract`: 1
- topic `payment`: 1
- topic `applicableLaw`: 1
- topic `liability`: 1

### Vanilla Dangerous Miss Clusters (VALID on void)
- topic `payment`: 8
- topic `conclusionOfContract`: 7
- topic `delivery`: 7
- topic `liability`: 4
- topic `warranty`: 4
- topic `withdrawal`: 4
- topic `applicability`: 1
- topic `severability`: 1
- topic `retentionOfTitle`: 1
- topic `applicableLaw`: 1
- topic `arbitration`: 1
- topic `contractLanguage`: 1
- topic `placeOfJurisdiction`: 1

### Vanilla Over-trigger Clusters (VOID on valid)
- none

### MCP Dangerous Miss Samples
- clause `722` | topics `payment` | status `VALID` | prerouting `PRICING / PRICE MODIFICATION` | text `5.1 Der Kaufpreis für die Waren und ihre Versendung ist bei Vertragsschluss sofort fällig und per Vorkasse, Lastschrifteneinzug, Amazon Payments, Kred`
- clause `724` | topics `warranty` | status `VALID` | prerouting `WARRANTY / DEFECT RIGHTS` | text `Im Falle eines wirksamen Wiederrufs sind beiderseits empfangene Leistungen zurück zu gewähren und gegebenenfalls gezogene Nutzungen herauszugeben. Der`
- clause `729` | topics `payment` | status `VALID` | prerouting `LIABILITY / DAMAGES` | text `Sollten Sie mit Ihrer Zahlung aus von Ihnen zu vertretenden Gründen in Verzug geraten, so behält sich <<NAME>> Online-Shop vor, Ihnen für die erste Ma`
- clause `733` | topics `payment` | status `VALID` | prerouting `PRICING / PRICE MODIFICATION` | text `Bei dieser Zahlart fällt eine Bearbeitungsgebühr von € 10,- an.`
- clause `734` | topics `warranty` | status `VALID` | prerouting `WARRANTY / DEFECT RIGHTS` | text `Beim Empfang der Ware muss die Lieferung auf Verpackungsschäden vom Empfänger geprüft. Offensichtliche Schäden müssen auf den Ablieferbeleg dokumentie`
- clause `737` | topics `delivery` | status `VALID` | prerouting `LIABILITY / DAMAGES` | text `5.3 Wenn das Produkt aus einem der oben genannten Gründe oder in anderen Fällen nicht verfügbar sein sollte, so wird <<NAME>> den Nutzer unverzüglich `
- clause `749` | topics `liability` | status `VALID` | prerouting `LIABILITY / DAMAGES` | text `Darüber hinaus übersendet <<NAME>> bei Nichtzahlung nach Lieferung der Waren der Kundin eine unverzügliche Zahlungsaufforderung und behält sich das Re`
- clause `751` | topics `warranty` | status `VALID` | prerouting `WARRANTY / DEFECT RIGHTS` | text `Der Verkäufer (im Hinblick auf die Käufe auf der Seite also <<NAME>>) haftet dem Verbraucher gegenüber für jeden Mangel, der zum Zeitpunkt der Produkt`
- clause `752` | topics `warranty` | status `VALID` | prerouting `WARRANTY / DEFECT RIGHTS` | text `Wenn Sie mangelhafte Produkte erhalten, so wenden Sie sich bitte unverzüglich an uns. Es gilt die gesetzliche Mangelgewährleistung. Jedoch sind Sie st`
- clause `753` | topics `payment,retentionOfTitle` | status `VALID` | prerouting `PRICING / PRICE MODIFICATION` | text `5.4 Die Zahlung erfolgt per SEPA-Lastschriftverfahren über Saferpay,Sofortüberweisung, PayPal oder per Kreditkarte (Visa, Eurocard/Mastercard). Bei Za`

### MCP Over-trigger Samples
- clause `218` | topics `conclusionOfContract` | prohibition `§ 309 Nr. 8a BGB` | text `Während der Laufzeit des Vertrages können wir zu jeder Zeit den Vertrag sowie alle unsere Rechte oder Pflichten im Rahmen des Vertrages übertragen ode`
- clause `315` | topics `warranty` | prohibition `§ 309 Nr. 8a BGB` | text `Sofern der Kunde Unternehmer ist, beträgt die Verjährungsfrist für die Gewährleistungsansprüche ein Jahr und die Firma <<NAME>> // <<NAME>> GmbH hat d`
- clause `500` | topics `payment` | prohibition `§ 309 Nr. 8a BGB` | text `4. Wählt der Kunde Lieferung und Finanzierung als Zahlart, kommt bei erfolgreichem Abschluss der Darlehensvertrag des Kunden mit der Consors Finanz - `
- clause `519` | topics `warranty` | prohibition `§ 309 Nr. 8a BGB` | text `4. Die Gewährleistung erstreckt sich nicht auf normalen Verschleiß, Abnutzung, äußere Einflüsse oder Bedienungs- und Anwendungsfehler. Die Gewährleist`
- clause `609` | topics `warranty` | prohibition `§ 309 Nr. 8a BGB` | text `9.4 Handelt es sich bei dem Kunden um einen Unternehmer ohne Kaufmannseigenschaft, so hat er offensichtliche Mängel innerhalb von 14 Tage zu rügen. Di`
- clause `612` | topics `warranty` | prohibition `§ 309 Nr. 8a BGB` | text `(5) Die Abtretung von Mängelansprüchen ist ausgeschlossen, es sei denn der Kunde ist Verbraucher.`
- clause `613` | topics `applicableLaw` | prohibition `§ 309 Nr. 8a BGB` | text `(1) Es gilt deutsches Recht. Bei Verbrauchern gilt diese Rechtswahl nur, soweit hierdurch der durch zwingende Bestimmungen des Rechts des Staates des `
- clause `715` | topics `liability,warranty` | prohibition `§ 309 Nr. 8a BGB` | text `Soweit nicht nachstehend ausdrücklich anders vereinbart, gilt das gesetzliche Mängelhaftungsrecht. Bei gebrauchten Waren gilt: wenn der Mangel nach Ab`
