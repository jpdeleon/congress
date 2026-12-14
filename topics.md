# Suggested Congress Data Topics

1. **Legislative Productivity Across Congresses**  
   Compare total bills, House Bills, Senate Bills, committees, and members per congress. Useful for spotting unusually active or quiet congresses. Implemented as the Plotly-backed chapter `chapters/01-congress-activity.md`.

2. **House vs Senate Agenda Differences**  
   Compare HB and SB volume by topic, scope, and filing date. This can show whether one chamber focuses more on local, national, or sectoral legislation.

3. **Policy Topic Trends Over Time**  
   Track recurring themes like education, health, labor, justice, infrastructure, environment, taxation, and local government across congresses.

4. **Local vs National Bills**  
   Analyze the `scope` field to see how much legislative attention goes to national reforms versus local bills such as cityhood, schools, hospitals, roads, or franchises.

5. **Most Prolific Bill Authors**  
   Rank legislators by authored bills, then break this down by congress, chamber, bill type, and policy area.

6. **Co-authorship Networks**  
   Use shared authorship on bills to map collaboration patterns among legislators. This could reveal clusters, cross-chamber cooperation, or highly connected lawmakers.

7. **Legislator Tenure and Output**  
   Compare how many congresses a person served with their bill authorship volume. Good question: do longer-serving legislators file broader or more numerous bills?

8. **Bill Filing Calendar**  
   Study when bills are filed: early vs late in a congress, monthly spikes, election-year patterns, or chamber-specific filing rhythms.

9. **Metadata Quality Audit**  
   Analyze missing dates, missing authors, missing subjects, missing abstracts, and missing download links. This is useful for improving the open data pipeline.

10. **Committee Density vs Legislative Output**  
    Compare committee counts with bill volume per congress. This can test whether more committee infrastructure correlates with more filed bills.

11. **Searchable Public Interest Topics**  
    Build focused chapters around keywords such as `education`, `health`, `climate`, `wages`, `tax`, `transport`, `barangay`, and `agriculture`.

12. **Local Government Legislation Map Proxy**  
    Even without explicit geography fields, local bill titles may mention cities, provinces, municipalities, and barangays. Extracting those names can show geographic concentration.

13. **Chamber Composition and Bill Volume**  
    Compare senator/representative counts with bill totals. Normalize as bills per member to avoid misleading raw totals.

14. **First 100 Days of a Congress**  
    Analyze what gets filed immediately after a congress opens. This can reveal early legislative priorities.

15. **Bill Title Language Analysis**  
    Study common verbs and phrases like `establishing`, `creating`, `declaring`, `amending`, `converting`, and `granting` to classify types of legislative action.

16. **Party-List vs District Representative Focus**  
    Compare the bill outputs, thematic areas, and scopes of Party-List representatives (representing sectoral interests) against District representatives (representing geographic constituencies).

17. **Refiled and Duplicate Bills**  
    Use text similarity algorithms to identify identical or highly similar bills that are refiled across different congresses, or duplicate bills filed concurrently by different members.

18. **Executive Priority Alignment (LEDAC and SONA)**  
    Cross-reference bill filings and passage rates with legislative priorities declared in presidential State of the Nation Addresses (SONA) or by the Legislative-Executive Development Advisory Council (LEDAC).

19. **Disaster and Calamity Response Cycles**  
    Analyze how quickly and in what volume Congress files bills in response to major natural disasters, typhoons, or public health crises (e.g., COVID-19).

20. **Political Dynasty Legislative Footprints**  
    Identify legislators belonging to established political families/dynasties (using sourced family relationships; shared surnames alone are insufficient) and compare their legislative focus (e.g., local infrastructure vs. national policy) with non-dynastic members.

21. **Gender and Representation in Policy Areas**  
    Use verified, sourced demographic data with unknowns retained to compare bill topics and authorship roles between demographic groups; outcome comparisons require bill-status data to identify gender-based differences in policy interest or influence.

22. **Amendments vs. New Statutes**  
    Measure the ratio of bills that seek to amend or repeal existing laws versus those that propose entirely new codes or charters. This shows whether Congress is mainly modifying existing frameworks or building new ones.

23. **Sponsorship vs. Co-authorship Networks**  
    Distinguish principal authors from co-authors or co-sponsors. Analyze who tends to co-author whose bills to identify legislative blocs, regional alliances, or cross-party coalitions.

24. **Urgency-Certified Bills Passage Rates**  
    Track bills certified as urgent by the President to measure how much faster they move through committee and chamber readings compared to standard bills.

25. **Vocabulary Richness and Complexity of Bill Titles**  
    Apply text metrics to analyze the length, vocabulary diversity, and readability of bill titles and abstracts over time or across different congresses.

## Best Initial Book Chapters

- **How Productive Was Each Congress?**
- **House Bills vs Senate Bills**
- **What Topics Dominate Philippine Legislation?**
- **Who Files the Most Bills?**
- **Local vs National Legislative Attention**
- **Legislative Filing Timelines**
- **Data Completeness and Open Data Gaps**
