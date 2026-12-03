# Models

This file is generated from the engine's model metadata by `engine/tools/make_model_docs.py`;
edit the model classes, not this file. Every model also displays this information in the
application (Model tab), and every theoretical value shown in the application carries its
formula, assumptions and reference.

Conventions: one *generation* is one life cycle (Moran model: N birth–death events).
Frequencies are of the first-listed allele unless stated. "Live" parameters can be changed
during a run (the change is recorded and replayed); the others define the initial state or
structure and need a restart.

Validation of each model against analytical results is described in [VALIDATION.md](VALIDATION.md).

## Contents

- [Wright–Fisher: one locus, diploid](#wf-locus) — `wf_locus` v1.0.0
- [Moran and Wright–Fisher: haploid, two alleles](#moran) — `moran` v1.0.0
- [Multilocus recombination and linkage disequilibrium](#multilocus) — `multilocus` v1.0.0
- [Quantitative trait: polygenic individual-based model](#quantitative) — `quantitative` v1.0.0
- [Spatial population on a grid (stepping-stone)](#spatial) — `spatial` v1.0.0
- [Sexual selection: female choice (Kirkpatrick 1982)](#sexual-selection) — `sexual_selection` v1.0.0
- [Two-population competition (Leslie–Gower)](#competition) — `competition` v1.0.0

<a id="wf-locus"></a>

## Wright–Fisher: one locus, diploid

`wf_locus` v1.0.0 · genotype-count model

Allele and genotype frequencies at one locus with k alleles in one or several demes, under drift, selection (with dominance and frequency dependence), mutation, migration, non-random mating, bottlenecks, founder events and optional density regulation.

### Equations and life cycle

- **Selection.** `p_i′ = Σ_g n_g w_g c_i(g) / (2 Σ_g n_g w_g),  c_i(g) = copies of A_i in g`
- **Mutation.** `p″ = p′ U,  U = [[1−u, u], [v, 1−v]] (k = 2)`
- **Dispersal.** `p_d‴ = Σ_e o_e M_ed p_e″ / Σ_e o_e M_ed,  o_e = offspring output of deme e`
- **Zygotes.** `P(A_iA_i) = p_i²(1−F) + p_iF,  P(A_iA_j) = 2p_ip_j(1−F)`
- **Sampling.** `n′ ~ Multinomial(N′, P)`
- **Drift.** `E[H_t] = H_0 Π_τ (1 − 1/(2N_τ))  (neutral, no mutation, F = 0)`

### Assumptions

- Discrete, non-overlapping generations; diploid, monoecious individuals.
- Selection acts on adult genotypes as differences in gamete contribution (fertility/viability).
- Order of events: selection → mutation → dispersal of offspring → zygote formation → sampling of N.
- Zygotes form by union of gametes with fixation index F (F = 0: random mating, Hardy–Weinberg).
- Fixed demography: each deme contributes offspring in proportion to its size (soft selection) and has exactly N individuals each generation.
- Regulated demography: expected offspring R₀·Σw/(1 + N(R₀−1)/K) per deme, Poisson-distributed numbers (hard selection; extinction possible).
- With k > 2 alleles, A1 is the focal allele for s and h; other alleles are selectively equivalent.

### Parameters

| Name | Symbol | Unit | Default | Live | Description |
|---|---|---|---|---|---|
| `demes` | D |  | 1 |  | Number of demes. Number of local populations (demes). One deme = a single panmictic population. |
| `N` | N | individuals | 100 | yes | Population size. Number of diploid individuals per deme (2N gene copies). With density regulation this is the initial size. |
| `demography` |  |  | fixed |  | Demography. 'fixed': classic Wright–Fisher, N individuals every generation (soft selection). 'regulated': Beverton–Holt growth with absolute fitness; the population can decline and go extinct (hard selection). |
| `size_schedule` |  |  | [] |  | Size schedule. Changes of N from a given generation onwards (fixed demography only). Used for bottlenecks: e.g. N = 10 from generation 50, N = 1000 from generation 55. |
| `founders` |  | individuals | — |  | Founders. If set, generation 0 is a random sample of this many individuals drawn from a source population with the initial frequencies (founder event). Later generations have size N. |
| `R0` | R₀ |  | 1.5 | yes | Growth factor at low density. Offspring per individual of fitness 1 when the population is small (regulated demography only). |
| `K` | K | individuals | 1000 | yes | Carrying capacity. Beverton–Holt carrying capacity per deme (regulated demography only). |
| `alleles` | k |  | 2 |  | Number of alleles. Alleles A1 … Ak at the locus. A1 is the focal allele for selection. |
| `p0` | p₀ |  | [0.5, 0.5] |  | Initial allele frequencies. Frequencies of A1 … Ak at generation 0 (they must sum to 1). |
| `p0_demes` |  |  | — |  | Initial frequencies per deme. Optional: one row of initial frequencies per deme (overrides p₀). |
| `F_init` | F₀ |  | 0 |  | Initial fixation index. Departure of generation 0 from Hardy–Weinberg proportions: genotype frequencies p²(1−F)+pF, 2pq(1−F), q²(1−F)+qF. F₀ = 1: no heterozygotes. |
| `F_mating` | F |  | 0 | yes | Inbreeding / non-random mating. Wright's fixation index of zygote formation each generation (0 = random mating; > 0 = excess of homozygotes, e.g. inbreeding). |
| `s` | s |  | 0 | yes | Selection coefficient. Relative fitness of A1A1 is 1+s, of A1Aj is 1+hs, of other genotypes 1. |
| `h` | h |  | 0.5 | yes | Dominance coefficient. h = 0.5 additive, h = 1 A1 dominant, h = 0 A1 recessive, h > 1 heterozygote advantage, h < 0 heterozygote disadvantage. |
| `fitness_matrix` |  |  | — |  | Genotype fitness matrix. Optional symmetric k×k matrix of genotype fitnesses w_ij (overrides s and h). |
| `fd_strength` | φ |  | 0 | yes | Frequency dependence. Each allele's fitness is multiplied by 1 + φ(1/k − p_i), averaged over the two alleles of a genotype. φ > 0 favours rare alleles (negative frequency dependence); φ < 0 favours common alleles. |
| `u` | u | per gene per generation | 0 | yes | Mutation rate A1 → A2. With k > 2 alleles: total mutation rate of every allele, spread equally over the k−1 other alleles (k-allele model). |
| `v` | v | per gene per generation | 0 | yes | Mutation rate A2 → A1. Back mutation (used only when k = 2). |
| `migration_model` |  |  | island |  | Migration model. Island: migrants go equally to all other demes. Stepping-stone: to adjacent demes (linear or circular). Custom: a full dispersal matrix. |
| `m` | m | per generation | 0 | yes | Migration rate. Fraction of each deme's offspring that disperse. |
| `migration_matrix` |  |  | — |  | Dispersal matrix. Custom model: entry (i, j) is the fraction of offspring of deme i that settle in deme j; rows sum to 1. |

### Recorded quantities

| Id | Quantity | Unit | Dimensions | Description |
|---|---|---|---|---|
| `p` | Allele frequency |  | deme × allele | Frequency of each allele among the 2N gene copies of each deme. |
| `p_meta` | Metapopulation allele frequency |  | allele | Allele frequency pooled over all demes (weighted by gene copies). |
| `geno` | Genotype frequency |  | deme × genotype | Observed genotype frequencies in each deme. |
| `H_obs` | Observed heterozygosity |  | deme | Proportion of heterozygous individuals. |
| `H_exp` | Expected heterozygosity |  | deme | Hardy–Weinberg expectation 1 − Σ p_i² computed from observed allele frequencies (gene diversity). |
| `F_IS` | Fixation index F_IS |  | deme | 1 − Hₒ/Hₑ. Positive: heterozygote deficit; negative: excess. |
| `hwe_chi2` | HWE χ² statistic |  | deme | Pearson χ² of observed vs Hardy–Weinberg genotype counts (df = k(k−1)/2). Unreliable when expected counts are below about 5. |
| `hwe_p` | HWE test P-value |  | deme | P-value of the χ² test of Hardy–Weinberg proportions. Under HWE, about 5 % of generations give P < 0.05 by chance. |
| `n_alleles` | Number of alleles present | alleles | deme | Allelic richness: alleles with at least one copy in the deme. |
| `w_mean` | Mean fitness |  | deme | Mean genotype fitness in each deme (including frequency dependence). |
| `N` | Population size | individuals | deme |  |
| `N_total` | Total population size | individuals | scalar |  |
| `G_ST` | Differentiation G_ST |  | scalar | Nei's (H_T − H_S)/H_T over occupied demes, demes weighted equally. |

### References

- Hardy GH (1908) Mendelian proportions in a mixed population. Science 28:49–50. doi:10.1126/science.28.706.49
- Weinberg W (1908) Über den Nachweis der Vererbung beim Menschen. Jh Ver vaterl Naturk Württemberg 64:369–382.
- Wright S (1931) Evolution in Mendelian populations. Genetics 16:97–159. doi:10.1093/genetics/16.2.97
- Wright S (1951) The genetical structure of populations. Ann Eugen 15:323–354. doi:10.1111/j.1469-1809.1949.tb02451.x
- Kimura M (1962) On the probability of fixation of mutant genes in a population. Genetics 47:713–719. doi:10.1093/genetics/47.6.713
- Kimura M, Ohta T (1969) The average number of generations until fixation of a mutant gene in a finite population. Genetics 61:763–771. doi:10.1093/genetics/61.3.763
- Kimura M, Crow JF (1964) The number of alleles that can be maintained in a finite population. Genetics 49:725–738. doi:10.1093/genetics/49.4.725
- Haldane JBS (1927) A mathematical theory of natural and artificial selection, Part V: Selection and mutation. Proc Camb Philos Soc 23:838–844. doi:10.1017/S0305004100015644
- Nei M (1973) Analysis of gene diversity in subdivided populations. PNAS 70:3321–3323. doi:10.1073/pnas.70.12.3321
- Nei M, Maruyama T, Chakraborty R (1975) The bottleneck effect and genetic variability in populations. Evolution 29:1–10. doi:10.1111/j.1558-5646.1975.tb00807.x
- Beverton RJH, Holt SJ (1957) On the Dynamics of Exploited Fish Populations. Fishery Investigations Ser. II, 19. London: HMSO.

<a id="moran"></a>

## Moran and Wright–Fisher: haploid, two alleles

`moran` v1.0.0 · genotype-count model

Compares the Moran process (overlapping generations, birth–death events) with Wright–Fisher reproduction for a haploid population with alleles A and B.

### Equations and life cycle

- **Moran transition.** `P(i→i+1) = a(i)·(1−δ(i)),  P(i→i−1) = (1−a(i))·δ(i)`
- **.** `a(i) = b(i)(1−u) + (1−b(i))v,  b(i) = ri/(ri + N − i),  δ(i) = d_A i/(d_A i + d_B(N−i))`
- **Moran fixation.** `u(i) = (1 − γ^i)/(1 − γ^N),  γ = d_A/(r·d_B)  (u = v = 0)`
- **WF fixation.** `u(p) ≈ (1 − e^{−2Nsp})/(1 − e^{−2Ns}),  s = r − 1`
- **Drift.** `Moran: E[H] × (1 − 2/N²) per event ≈ e^{−2t/N};  WF: E[H] × (1 − 1/N) per generation`

### Assumptions

- Haploid, asexual individuals; constant population size N.
- Moran: at each event one individual reproduces (probability ∝ r for A, 1 for B) and one individual dies (probability ∝ d_A, d_B), chosen independently among the N individuals present before the birth; the offspring replaces it. One generation = N events.
- Wright–Fisher: N offspring drawn from parents with probability ∝ r; death weights are not used.
- Mutation happens at birth.

### Parameters

| Name | Symbol | Unit | Default | Live | Description |
|---|---|---|---|---|---|
| `scheme` |  |  | moran |  | Reproduction scheme. Moran: overlapping generations, one birth and one death per event, N events per generation. Wright–Fisher: the whole population is replaced each generation. |
| `N` | N | haploid individuals | 100 |  | Population size.  |
| `p0` | p₀ |  | 0.5 |  | Initial frequency of A. Rounded to the nearest whole number of individuals. |
| `r` | r |  | 1 | yes | Relative birth fitness of A. Probability of being chosen to reproduce is proportional to r for A and 1 for B. |
| `d_A` | d_A |  | 1 | yes | Death weight of A. Moran scheme only: probability of being chosen to die is proportional to d_A for A and d_B for B. |
| `d_B` | d_B |  | 1 | yes | Death weight of B. Moran scheme only. |
| `u` | u | per birth | 0 | yes | Mutation rate A → B.  |
| `v` | v | per birth | 0 | yes | Mutation rate B → A.  |

### Recorded quantities

| Id | Quantity | Unit | Dimensions | Description |
|---|---|---|---|---|
| `p` | Frequency of A |  | scalar |  |
| `H` | Heterozygosity 2p(1−p) |  | scalar | Probability that two individuals drawn with replacement differ. |
| `n_A` | Number of A individuals | individuals | scalar |  |
| `changes` | Allele-count changes | events per generation | scalar | Moran: number of birth–death events that changed the count of A during the generation. Wright–Fisher: |Δn_A|. |

### References

- Moran PAP (1958) Random processes in genetics. Proc Camb Philos Soc 54:60–71. doi:10.1017/S0305004100033193
- Ewens WJ (2004) Mathematical Population Genetics I. Theoretical Introduction, 2nd ed. Springer.
- Kimura M (1962) On the probability of fixation of mutant genes in a population. Genetics 47:713–719.

<a id="multilocus"></a>

## Multilocus recombination and linkage disequilibrium

`multilocus` v1.0.0 · individual-based

Individual-based Wright–Fisher population of diploids with L linked biallelic loci: recombination, decay of linkage disequilibrium, and genetic hitchhiking of neutral loci linked to a selected locus.

### Equations and life cycle

- **LD.** `D = p₁₁ − p₁·p₂,  r² = D²/(p₁q₁p₂q₂)`
- **Decay.** `D_t = D₀ (1 − c)^t  (infinite population, neutral)`
- **Map.** `c(k intervals) = [1 − (1 − 2r)^k]/2`
- **Drift–recombination.** `E[r²] ≈ 1/(1 + 4Nc)`

### Assumptions

- Wright–Fisher population of N monoecious diploids; parents drawn with probability ∝ fitness (self-fertilisation possible with probability ≈ 1/N, as in the ideal population).
- Recombination: independent crossovers in each interval with probability r (no interference).
- At most one selected locus; all other loci are neutral.

### Parameters

| Name | Symbol | Unit | Default | Live | Description |
|---|---|---|---|---|---|
| `N` | N | diploid individuals | 500 |  | Population size.  |
| `loci` | L |  | 5 |  | Number of loci. Biallelic loci in a row on one chromosome (alleles 0 and 1). |
| `r` | r |  | 0.1 |  | Recombination fraction between adjacent loci. Probability of an odd number of crossovers between neighbouring loci per meiosis (0.5 = unlinked). |
| `p0` | p₀ |  | 0.5 |  | Initial frequency of allele 1 (neutral loci).  |
| `initial_ld` |  |  | equilibrium |  | Initial linkage disequilibrium. 'equilibrium': alleles assigned independently (D ≈ 0). 'coupling': each chromosome carries either all 1 alleles (probability p₀) or all 0 alleles, so D = p₀(1−p₀) is maximal. |
| `selected_locus` |  |  | 0 |  | Selected locus (0 = none). Position (1…L) of the locus under selection; 0 means all loci are neutral. |
| `selected_p0` |  |  | 0.002 |  | Initial frequency of the favoured allele. Allele 1 at the selected locus is placed on this fraction of chromosomes (at least one copy), chosen at random: a new mutation when tiny. |
| `s` | s |  | 0 | yes | Selection coefficient. Fitness 1+s (11), 1+hs (10), 1 (00) at the selected locus. |
| `h` | h |  | 0.5 | yes | Dominance coefficient.  |
| `mu` | μ | per locus per gamete | 0 | yes | Mutation rate. Symmetric: 0 → 1 and 1 → 0 at the same rate. |

### Recorded quantities

| Id | Quantity | Unit | Dimensions | Description |
|---|---|---|---|---|
| `p` | Allele-1 frequency |  | locus |  |
| `H_exp` | Expected heterozygosity |  | locus | 2p(1−p) at each locus. |
| `D_adj` | Linkage disequilibrium D (adjacent loci) |  | pair | D = p₁₁ − p₁p₂ between neighbouring loci, from the 2N gametes. |
| `r2_adj` | r² (adjacent loci) |  | pair |  |
| `D_sel` | D with the selected locus |  | locus | Linkage disequilibrium between each locus and the selected locus. |
| `H_hap` | Haplotype diversity |  | scalar | 1 − Σ f_h², f_h = frequency of each distinct chromosome. |
| `n_hap` | Number of distinct haplotypes |  | scalar |  |
| `w_mean` | Mean fitness |  | scalar |  |

### References

- Robbins RB (1918) Some applications of mathematics to breeding problems III. Genetics 3:375–389. doi:10.1093/genetics/3.4.375
- Lewontin RC (1964) The interaction of selection and linkage. I. General considerations; heterotic models. Genetics 49:49–67. doi:10.1093/genetics/49.1.49
- Sved JA (1971) Linkage disequilibrium and homozygosity of chromosome segments in finite populations. Theor Popul Biol 2:125–141. doi:10.1016/0040-5809(71)90011-6
- Maynard Smith J, Haigh J (1974) The hitch-hiking effect of a favourable gene. Genet Res 23:23–35. doi:10.1017/S0016672300014634

<a id="quantitative"></a>

## Quantitative trait: polygenic individual-based model

`quantitative` v1.0.0 · individual-based

A continuous trait determined by many additive loci plus environmental noise. Truncation, directional, stabilizing and disruptive selection; moving optimum; breeder's equation versus the true response; extinction under environmental change.

### Equations and life cycle

- **Phenotype.** `z = G + E,  V_P = V_A + V_E,  h² = V_A/V_P`
- **Robertson–Price.** `S = cov(w, z)/w̄,   Δz̄ = cov(w, A)/w̄ (additive inheritance)`
- **Breeder's equation.** `R = h² S`
- **Truncation.** `S = i σ_P,  i = φ(x)/P,  x = Φ⁻¹(1 − P)`
- **Gaussian optimum.** `Δz̄ = V_A (θ − z̄)/(ω² + V_P)`
- **Gradients.** `β = S/V_P,   γ = cov(w, (z−z̄)²)/(w̄ V_P²)`
- **Drift.** `E[V_A(t)] = V_A(0)(1 − 1/(2N))^t  (neutral, no mutation)`

### Assumptions

- Discrete generations; hermaphrodite diploids; parents drawn independently with probability ∝ fitness (random mating, selfing with probability ≈ 1/N).
- Genotypic value = z̄₀ + α Σ_loci (number of + alleles − 2p₀): purely additive, no dominance or epistasis; loci are unlinked (free recombination).
- Phenotype z = G + E with E ~ Normal(0, V_E), independent of genotype (no G×E, no maternal effects).
- Breeder's equation R = h²S assumes a linear regression of offspring on parental phenotype; the theoretical curve also assumes constant variances (no drift, no Bulmer effect, no allele frequency change) and a normal phenotype distribution.

### Parameters

| Name | Symbol | Unit | Default | Live | Description |
|---|---|---|---|---|---|
| `N` | N | individuals | 500 |  | Population size. Fixed demography: N individuals every generation. Regulated: initial size. |
| `demography` |  |  | fixed |  | Demography. 'fixed': constant N (selection changes who reproduces, not how many). 'regulated': the number of offspring depends on absolute fitness and density (Beverton–Holt); poorly adapted populations decline and may go extinct. |
| `R0` | R₀ |  | 2 | yes | Growth factor at low density. Offspring per individual of absolute fitness 1 at low density. |
| `K` | K |  | 1000 | yes | Carrying capacity.  |
| `loci` | L |  | 50 |  | Number of loci. Additive, unlinked (freely recombining) biallelic loci of equal effect. |
| `p0` | p₀ |  | 0.5 |  | Initial frequency of + alleles.  |
| `VG0` | V_A(0) |  | 1 |  | Initial additive genetic variance. Sets the allelic effect α = √(V_A / (2Lp₀(1−p₀))). |
| `VE` | V_E |  | 1 | yes | Environmental variance. Variance of the non-heritable, normally distributed deviation. |
| `mean0` | z̄₀ |  | 0 |  | Initial mean phenotype.  |
| `mu` | μ | per allele per generation | 0 | yes | Mutation rate. Symmetric: + → − and − → + at the same rate. |
| `selection` |  |  | none | yes | Selection regime. Truncation: only the top (or bottom) fraction reproduces. Directional: W = exp(β(z − θ)). Stabilizing: W = exp(−(z−θ)²/(2ω²)). Disruptive: W = 1 − c·exp(−(z−θ)²/(2ω²)). |
| `truncation_fraction` |  |  | 0.2 | yes | Proportion selected.  |
| `truncation_direction` |  |  | upper | yes | Truncation direction.  |
| `beta` | β |  | 0.2 | yes | Directional selection strength. For W = exp(βz), β equals the selection gradient. |
| `theta` | θ |  | 0 | yes | Optimum / reference phenotype.  |
| `theta_rate` |  | per generation | 0 | yes | Rate of change of the optimum. θ increases by this amount every generation (moving optimum, environmental change). |
| `omega` | ω |  | 3 | yes | Width of the fitness function. Larger ω = weaker stabilizing or disruptive selection. |
| `disruptive_c` | c |  | 0.5 | yes | Depth of the fitness valley.  |

### Recorded quantities

| Id | Quantity | Unit | Dimensions | Description |
|---|---|---|---|---|
| `z_mean` | Mean phenotype |  | scalar |  |
| `V_P` | Phenotypic variance |  | scalar |  |
| `V_A` | Additive genetic variance |  | scalar | Variance of breeding values (exact: the genotypic values are additive). |
| `V_E` | Environmental variance (realised) |  | scalar |  |
| `h2` | Heritability |  | scalar | V_A / V_P. |
| `S` | Selection differential |  | scalar | Fitness-weighted mean phenotype minus mean phenotype = cov(w, z)/w̄ (Robertson–Price). |
| `R_pred` | Breeder's equation prediction h²S |  | scalar | Predicted change of mean phenotype from this generation to the next. |
| `R_price` | Expected response cov(w, A)/w̄ |  | scalar | Selection differential on breeding values: the exact expected response for additive, unbiased inheritance (not observable in real populations). |
| `beta` | Linear selection gradient |  | scalar | S / V_P. |
| `gamma` | Quadratic selection gradient |  | scalar | cov(w, (z − z̄)²)/(w̄ V_P²) (Lande & Arnold 1983; assumes normal z). Negative: stabilizing; positive: disruptive. |
| `h2_po` | Offspring–midparent regression slope |  | scalar | Slope of offspring phenotype on mid-parent phenotype for the offspring born in this generation; an estimate of h² of the parents' generation. |
| `W_mean` | Mean absolute fitness |  | scalar |  |
| `theta` | Optimum θ |  | scalar |  |
| `p_mean` | Mean frequency of + alleles |  | scalar |  |
| `fixed_loci` | Fixed loci | loci | scalar |  |
| `N` | Population size | individuals | scalar |  |
| `phenotypes` | Phenotype distribution |  | snapshot | All phenotypes of the population at regular intervals. |

### References

- Lush JL (1937) Animal Breeding Plans. Ames: Collegiate Press.
- Falconer DS, Mackay TFC (1996) Introduction to Quantitative Genetics, 4th ed. Harlow: Longman.
- Price GR (1970) Selection and covariance. Nature 227:520–521. doi:10.1038/227520a0
- Lande R (1976) Natural selection and random genetic drift in phenotypic evolution. Evolution 30:314–334. doi:10.1111/j.1558-5646.1976.tb00911.x
- Lande R, Arnold SJ (1983) The measurement of selection on correlated characters. Evolution 37:1210–1226. doi:10.1111/j.1558-5646.1983.tb00236.x
- Bulmer MG (1971) The effect of selection on genetic variability. Am Nat 105:201–211. doi:10.1086/282718
- Gomulkiewicz R, Holt RD (1995) When does evolution by natural selection prevent extinction? Evolution 49:201–207. doi:10.1111/j.1558-5646.1995.tb05971.x

<a id="spatial"></a>

## Spatial population on a grid (stepping-stone)

`spatial` v1.0.0 · genotype-count model

A landscape of demes with local density regulation, local selection along an environmental gradient, dispersal between neighbouring cells, barriers and range expansion.

### Equations and life cycle

- **Local selection.** `w̄ = p²(1+s) + 2pq(1+hs) + q²,  p′ = [p²(1+s) + pq(1+hs)]/w̄`
- **Growth.** `λ = R₀ w̄ N / (1 + N(R₀ − 1)/K)`
- **Dispersal.** `λ_in(x) = Σ_y λ(y) M(y→x),   p_in = Σ λ p′ M / λ_in`
- **Cline width.** `w ≈ σ √(6/s)  (step environment, additive selection, σ² = dispersal variance)`
- **Wave speed.** `v ≈ σ √(2 ln R₀)  (Fisher–KPP)`

### Assumptions

- Each cell is a Wright–Fisher deme with random mating (Hardy–Weinberg zygotes).
- Per generation and cell: viability selection on genotypes → mutation → Beverton–Holt reproduction R₀·w̄·N/(1 + N(R₀−1)/K) → dispersal of offspring → Poisson number of settlers and binomial sampling of their 2N genes.
- Dispersal: fraction m spread equally over the neighbours; shares pointing outside the grid stay home (reflecting edges); migrants entering unsuitable cells (barrier) die.
- Selection is hard: maladapted cells produce fewer offspring.

### Parameters

| Name | Symbol | Unit | Default | Live | Description |
|---|---|---|---|---|---|
| `width` |  | cells | 30 |  | Grid width.  |
| `height` |  | cells | 10 |  | Grid height.  |
| `K` | K | individuals | 50 | yes | Carrying capacity per cell.  |
| `R0` | R₀ |  | 2 | yes | Growth factor at low density.  |
| `m` | m |  | 0.2 | yes | Dispersal rate. Fraction of offspring that move to a neighbouring cell. |
| `neighbourhood` |  |  | 4 |  | Neighbourhood. 4: von Neumann (N, S, E, W). 8: Moore (with diagonals). |
| `barrier` |  |  | False | yes | Barrier. An unsuitable column in the middle of the grid. Migrants entering it die. |
| `barrier_gap` |  | cells | 0 | yes | Openings in the barrier. Number of suitable cells left open in the middle of the barrier. |
| `gradient` |  |  | none | yes | Selection gradient. Local selection coefficient s(x) on allele A1 along the x-axis: linear from −s_max (left) to +s_max (right), or a step from −s_max to +s_max at the centre. |
| `s_max` | s_max |  | 0 | yes | Maximum selection coefficient. Fitness of A1A1 is 1+s(x), A1A2 1+h·s(x), A2A2 1. |
| `h` | h |  | 0.5 | yes | Dominance coefficient.  |
| `initial_range` |  |  | everywhere |  | Initially occupied cells. 'left_edge' and 'centre' start a range expansion from a few cells. |
| `initial_pattern` |  |  | uniform |  | Initial allele frequencies. 'uniform': p₀ everywhere. 'secondary_contact': A1 fixed in the left half, A2 in the right half. |
| `p0` | p₀ |  | 0.5 |  | Initial frequency of A1.  |
| `u` | u |  | 0 | yes | Mutation rate A1 → A2.  |
| `v` | v |  | 0 | yes | Mutation rate A2 → A1.  |

### Recorded quantities

| Id | Quantity | Unit | Dimensions | Description |
|---|---|---|---|---|
| `N_total` | Total population size | individuals | scalar |  |
| `occupied` | Occupied cells | cells | scalar |  |
| `front` | Range front (rightmost occupied column) | cells | scalar |  |
| `p_mean` | Mean frequency of A1 |  | scalar | Weighted by gene copies over the whole landscape. |
| `H_S` | Mean local heterozygosity |  | scalar | Mean of 2p(1−p) over occupied cells weighted by population size. |
| `G_ST` | Differentiation G_ST |  | scalar | (H_T − H_S)/H_T over occupied cells, weighted by population size. |
| `w_mean` | Mean relative fitness |  | scalar | Population-weighted mean of local mean fitness (local adaptation raises it). |
| `cline` | Cline: frequency of A1 by column |  | column | Frequency of A1 in each column (gene-weighted across rows). |
| `density_x` | Density by column | individuals per cell | column |  |
| `density_map` | Population density map | individuals | snapshot |  |
| `p_map` | Allele A1 frequency map |  | snapshot |  |

### References

- Kimura M, Weiss GH (1964) The stepping stone model of population structure and the decrease of genetic correlation with distance. Genetics 49:561–576.
- Haldane JBS (1948) The theory of a cline. J Genet 48:277–284. doi:10.1007/BF02986626
- Slatkin M (1973) Gene flow and selection in a cline. Genetics 75:733–756. doi:10.1093/genetics/75.4.733
- Fisher RA (1937) The wave of advance of advantageous genes. Ann Eugen 7:355–369.
- Edmonds CA, Lillie AS, Cavalli-Sforza LL (2004) Mutations arising in the wave front of an expanding population. PNAS 101:975–979. doi:10.1073/pnas.0308064100

<a id="sexual-selection"></a>

## Sexual selection: female choice (Kirkpatrick 1982)

`sexual_selection` v1.0.0 · individual-based

Two haploid loci: a male ornament T with a viability cost and a female preference P for it. Shows the line of neutral equilibria, the genetic correlation (linkage disequilibrium) between trait and preference built by mate choice, and drift along the line.

### Equations and life cycle

- **Male success.** `t_f = (1−p)·t* + p·a₂t*/(1 + (a₂−1)t*),  t* = t(1−s)/(1 − st)`
- **Equilibria.** `t′ = (t + t_f)/2 = t  ⇔  p = s[1 + (a₂(1−s) − 1)t] / ((1−s)(a₂ − 1))`
- **Line ends.** `t̂ = 0 at p = s/((a₂−1)(1−s)),  t̂ = 1 at p = a₂s/(a₂−1)`

### Assumptions

- Haploid, sexual organisms; discrete generations; sexes assigned at birth with probability 1/2.
- Viability selection acts only on T2 males (survival 1 − s); females and T1 males survive.
- Each newborn has a mother drawn uniformly among females (no fecundity selection, no cost of choice); the father is drawn among surviving males with weight a₂ for T2 males if the mother carries P2, uniformly otherwise.
- Offspring inherit T and P from the two parents with recombination fraction r.

### Parameters

| Name | Symbol | Unit | Default | Live | Description |
|---|---|---|---|---|---|
| `N` | N | haploid individuals | 2000 |  | Population size. Number of newborns each generation (sexes 1:1 on average). |
| `t0` | t₀ |  | 0.2 |  | Initial frequency of trait allele T2. T2 males carry the ornament; the allele is carried but not expressed by females. |
| `p0` | p₀ |  | 0.6 |  | Initial frequency of preference allele P2. P2 females prefer ornamented (T2) males; the allele is carried but not expressed by males. |
| `s` | s |  | 0.2 | yes | Viability cost of the ornament. T2 males survive to mating with probability 1 − s. |
| `a` | a₂ |  | 3 | yes | Preference strength. A P2 female is a₂ times more likely to mate with a given T2 male than with a T1 male. |
| `r` | r |  | 0.5 |  | Recombination fraction between T and P.  |
| `mu` | μ | per locus per generation | 0 | yes | Mutation rate. Symmetric mutation at both loci. |

### Recorded quantities

| Id | Quantity | Unit | Dimensions | Description |
|---|---|---|---|---|
| `t` | Frequency of trait allele T2 |  | scalar |  |
| `p` | Frequency of preference allele P2 |  | scalar |  |
| `D` | Linkage disequilibrium D(T, P) |  | scalar | Association between ornament and preference alleles among newborns, generated by assortative choice. |
| `r_TP` | Correlation T–P |  | scalar | D / √(t(1−t)p(1−p)). |
| `males_surviving` | Males surviving to mate | individuals | scalar |  |
| `mating_success_T2` | Relative mating success of T2 males |  | scalar | Matings per surviving T2 male divided by matings per surviving T1 male. |
| `N` | Population size | individuals | scalar |  |

### References

- Kirkpatrick M (1982) Sexual selection and the evolution of female choice. Evolution 36:1–12. doi:10.1111/j.1558-5646.1982.tb05003.x
- Kuijper B, Pen I, Weissing FJ (2012) A guide to sexual selection theory. Annu Rev Ecol Evol Syst 43:287–311 (supplement, eq. A4). doi:10.1146/annurev-ecolsys-110411-160245
- Lande R (1981) Models of speciation by sexual selection on polygenic traits. PNAS 78:3721–3725.

<a id="competition"></a>

## Two-population competition (Leslie–Gower)

`competition` v1.0.0 · genotype-count model

Two populations competing for shared resources, with demographic stochasticity. Coexistence, competitive exclusion and priority effects depending on intra- versus inter-population competition.

### Equations and life cycle

- **Dynamics.** `N_i′ ~ Poisson( λ_i N_i / (1 + α_i1 N₁ + α_i2 N₂) )`
- **Single population.** `K_i = (λ_i − 1)/α_ii`
- **Invasion.** `1 invades 2 at equilibrium iff λ₁ − 1 > α₁₂ K₂`

### Assumptions

- Discrete, non-overlapping generations; asexual reproduction; no evolution within populations.
- Expected offspring per individual of population i: λ_i/(1 + α_i1 N₁ + α_i2 N₂) (Leslie–Gower).
- Demographic stochasticity: offspring numbers are Poisson-distributed; extinction is possible.

### Parameters

| Name | Symbol | Unit | Default | Live | Description |
|---|---|---|---|---|---|
| `N1_0` |  | individuals | 20 |  | Initial size of population 1.  |
| `N2_0` |  | individuals | 20 |  | Initial size of population 2.  |
| `lambda1` | λ₁ |  | 2 | yes | Growth factor of population 1. Offspring per individual in the absence of competition. |
| `lambda2` | λ₂ |  | 2 | yes | Growth factor of population 2.  |
| `a11` | α₁₁ |  | 0.002 | yes | Competition within population 1. Effect of one individual of population 1 on population 1. |
| `a12` | α₁₂ |  | 0.001 | yes | Effect of population 2 on population 1.  |
| `a21` | α₂₁ |  | 0.001 | yes | Effect of population 1 on population 2.  |
| `a22` | α₂₂ |  | 0.002 | yes | Competition within population 2.  |

### Recorded quantities

| Id | Quantity | Unit | Dimensions | Description |
|---|---|---|---|---|
| `N1` | Size of population 1 | individuals | scalar |  |
| `N2` | Size of population 2 | individuals | scalar |  |
| `N_total` | Total size | individuals | scalar |  |
| `freq1` | Relative frequency of population 1 |  | scalar | N₁/(N₁ + N₂). |
| `growth1` | Per-capita growth of population 1 |  | scalar | Expected offspring per individual N₁′/N₁ for the current densities. |
| `growth2` | Per-capita growth of population 2 |  | scalar |  |

### References

- Leslie PH, Gower JC (1958) The properties of a stochastic model for two competing species. Biometrika 45:316–330. doi:10.1093/biomet/45.3-4.316
- Cushing JM, Levarge S, Chitnis N, Henson SM (2004) Some discrete competition models and the competitive exclusion principle. J Differ Equ Appl 10:1139–1151. doi:10.1080/10236190410001652739
- Gause GF (1934) The Struggle for Existence. Baltimore: Williams & Wilkins.
