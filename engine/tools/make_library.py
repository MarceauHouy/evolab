# Regenerates engine/evolab/library/*.json (the JSON files are what the engine ships).
# Usage: python tools/make_library.py evolab/library
import json, os, sys
OUT = sys.argv[1]
V = {"wf_locus":"1.0.0","moran":"1.0.0","multilocus":"1.0.0","quantitative":"1.0.0","spatial":"1.0.0","sexual_selection":"1.0.0","competition":"1.0.0"}
def G(id, label, role="experimental", **ov): return {"id":id,"label":label,"role":role,"overrides":ov}
def E(num, slug, title, model, params, groups, reps, gens, seed, guide, description="", interventions=None):
    d = {"format":"evolab-protocol","format_version":1,"title":title,"description":description,
         "library_id":f"{num:02d}-{slug}","model":{"id":model,"version":V[model]},"parameters":params,
         "groups":groups,"replicates":reps,"generations":gens,"seed":seed,"interventions":interventions or [],
         "guide":guide}
    with open(os.path.join(OUT, f"{num:02d}-{slug}.json"),"w") as f: json.dump(d, f, indent=2, ensure_ascii=False); f.write("\n")
def guide(objective, question, init, iv, dv, assumptions, expected, obs, level="secondary", plots=()):
    return {"objective":objective,"question":question,"initial_conditions":init,"independent_variables":iv,
            "dependent_variables":dv,"assumptions":assumptions,"expected":expected,"observations":obs,"level":level,
            "suggested_plots":list(plots)}
WF = ["Wright–Fisher population: discrete generations, random mating, constant size unless stated.",
      "One locus; the model tracks genotype counts, not individual organisms."]

E(1,"hardy-weinberg","Hardy–Weinberg equilibrium after one generation of random mating","wf_locus",
  {"N":1000,"p0":[0.3,0.7],"F_init":1.0},
  [G("random","Random mating","control"), G("inbred","Inbreeding (F = 0.5)",F_mating=0.5)],10,20,1001,
  guide("See how genotype frequencies relate to allele frequencies under random and non-random mating.",
        "If a population starts with no heterozygotes, how quickly do Hardy–Weinberg proportions appear, and what does inbreeding change?",
        "1000 individuals: 30 % A1A1, 70 % A2A2, no heterozygotes (F₀ = 1). Allele frequency of A1 = 0.3.",
        ["Mating system (fixation index F)"],["Genotype frequencies","Observed and expected heterozygosity","F_IS","HWE test P-value"],
        WF+["No selection, mutation or migration."],
        "Random mating: from generation 1 the genotype frequencies are expected to be p², 2pq, q² = 0.09, 0.42, 0.49 (up to sampling noise), and the allele frequencies do not change except by drift. Under Hardy–Weinberg, about 5 % of generations give a test P-value below 0.05 by chance alone. With F = 0.5 the expected heterozygosity of zygotes is (1 − F)·2pq ≈ 0.21 every generation, so F_IS stays near 0.5.",
        ["Compare observed heterozygosity at generation 0 and 1.","Count the generations with P < 0.05 in the random-mating group.","Check whether the allele frequency of A1 changes when the genotype frequencies change."],
        plots=["geno","H_obs","F_IS","hwe_p"]))

E(2,"drift-population-size","Genetic drift in small and large populations","wf_locus",
  {"N":250,"p0":[0.5,0.5]},
  [G("large","Large population (N = 250)","control"),G("medium","Medium population (N = 50)",N=50),G("small","Small population (N = 10)",N=10)],20,200,1002,
  guide("Measure how population size controls the speed of random genetic drift.",
        "How does the size of a population affect the rate at which allele frequencies wander and genetic variation is lost?",
        "Two neutral alleles at equal frequency (p₀ = 0.5) in every replicate.",["Population size N"],["Allele frequency","Expected heterozygosity","Fixation and loss of A1"],
        WF+["Neutral alleles: no selection, mutation or migration."],
        "The mean of p over replicates stays at 0.5. The variance among replicates grows as p₀q₀[1 − (1 − 1/(2N))ᵗ] and expected heterozygosity decays as H₀(1 − 1/(2N))ᵗ, so drift is faster when N is small. Every replicate eventually fixes A1 (probability 0.5) or loses it; the mean time to fixation, given fixation, is about 2.8N generations (Kimura & Ohta 1969).",
        ["Compare the spread of trajectories between groups at generation 50.","Overlay the theoretical heterozygosity curve and compare with the replicate mean.","Use Analysis ▸ Fixation to count fixations per group."],
        plots=["p","H_exp"]))

E(3,"selection-dominant","Natural selection on a dominant advantageous allele","wf_locus",
  {"N":1000,"p0":[0.01,0.99],"s":0.05,"h":1.0},
  [G("neutral","Neutral (s = 0)","control",s=0.0),G("dominant","Dominant A1 (s = 0.05, h = 1)")],10,400,1003,
  guide("Follow the spread of an advantageous allele whose effect is dominant.",
        "How does dominance shape the trajectory of an advantageous allele as it becomes common?",
        "A1 at 1 % in 1000 individuals; fitness 1+s for A1A1 and A1A2, 1 for A2A2.",["Selection coefficient s (with h = 1)"],["Frequency of A1","Mean fitness"],
        WF+["Viability/fertility selection on genotypes; no mutation."],
        "A dominant allele is visible to selection in heterozygotes, so it increases quickly while rare. As A1 becomes common, the remaining A2 alleles are mostly hidden in heterozygotes, which have the same fitness as A1A1, so the last A2 copies are removed slowly (Δq ≈ −sq² when q is small). The deterministic curve shows the infinite-population expectation; a rare allele can still be lost by drift early on.",
        ["Compare the speed of increase at low and at high frequency of A1.","Note replicates where A1 was lost while rare."],plots=["p","w_mean"]))

E(4,"selection-recessive","Natural selection on a recessive advantageous allele","wf_locus",
  {"N":2000,"p0":[0.05,0.95],"s":0.05,"h":0.0},
  [G("neutral","Neutral (s = 0)","control",s=0.0),G("recessive","Recessive A1 (h = 0)"),G("additive","Additive A1 (h = 0.5)",h=0.5)],10,600,1004,
  guide("Contrast selection on a recessive allele with selection on an additive one.",
        "Why does an advantageous recessive allele spread so slowly at first?",
        "A1 at 5 % in 2000 individuals; s = 0.05.",["Dominance coefficient h"],["Frequency of A1","Genotype frequencies"],
        WF+["No mutation; A1A1 fitness 1+s."],
        "While A1 is rare it occurs almost only in heterozygotes, which selection cannot see when h = 0, so Δp ≈ sp² is very small and the frequency changes mainly by drift. Once A1 is common, homozygotes are frequent and the increase accelerates. The additive allele (h = 0.5, Δp ≈ spq/2) rises faster at first. Compare with the deterministic curves.",
        ["Estimate the generation at which each group reaches p = 0.5.","Inspect the genotype frequencies while A1 is rare."],plots=["p","geno"]))

E(5,"mutation-selection","Mutation–selection equilibrium","wf_locus",
  {"N":50000,"p0":[0.0,1.0],"s":-0.1,"h":0.0,"v":0.0001},
  [G("recessive","Deleterious recessive (h = 0)","control"),G("additive","Deleterious additive (h = 0.5)",h=0.5)],5,1500,1005,
  guide("Find the frequency at which recurrent mutation and purifying selection balance.",
        "At what frequency does a deleterious allele persist when mutation keeps creating it?",
        "A large population (N = 50 000) initially without A1; mutation A2 → A1 at v = 10⁻⁴ per gene per generation; A1A1 fitness 1 − 0.1.",
        ["Dominance of the deleterious allele"],["Frequency of A1"],WF+["No back mutation (u = 0)."],
        "The frequency rises and levels off near the mutation–selection balance: q̂ ≈ √(v/|s|) ≈ 0.032 for a recessive allele and q̂ ≈ v/(h|s|) = 0.002 for an additive one (Haldane 1927). The exact deterministic equilibrium is shown in the theory panel; drift causes fluctuations around it.",
        ["Compare the plateau of each group with the theoretical values.","Explain why recessive deleterious alleles reach higher frequencies."],level="undergraduate",plots=["p"]))

E(6,"founder-effect","Founder effect","wf_locus",
  {"N":500,"alleles":4,"p0":[0.4,0.3,0.2,0.1]},
  [G("source","No founder event (N = 500)","control"),G("f50","50 founders",founders=50),G("f5","5 founders",founders=5)],20,50,1006,
  guide("Measure the genetic consequences of founding a population with few individuals.",
        "How many founders are needed to carry most of the source population's genetic variation?",
        "Source population with four alleles at frequencies 0.4, 0.3, 0.2, 0.1. Founders are drawn at random; the new population then has 500 individuals.",
        ["Number of founders"],["Number of alleles present","Expected heterozygosity","Allele frequencies"],WF+["Neutral alleles, no mutation."],
        "A sample of n founders retains each allele of frequency x with probability 1 − (1 − x)²ⁿ, so rare alleles are often missing when n is small (for n = 5 the 10 % allele is absent with probability ≈ 0.35). Expected heterozygosity of the founders is H(1 − 1/(2n)). Founding also shifts allele frequencies at random away from the source values.",
        ["Compare the number of alleles at generation 0 between groups.","Compare the allele frequencies of the founders with the source frequencies."],plots=["n_alleles","H_exp","p"]))

E(7,"bottleneck","Population bottleneck","wf_locus",
  {"N":1000,"alleles":4,"p0":[0.55,0.25,0.15,0.05]},
  [G("control","No bottleneck","control"),G("bottleneck","Bottleneck: N = 10 for 5 generations",size_schedule=[{"generation":20,"N":10},{"generation":25,"N":1000}])],20,100,1007,
  guide("Observe how a temporary reduction in size affects allelic richness and heterozygosity.",
        "Does a short bottleneck reduce heterozygosity and the number of alleles to the same extent?",
        "1000 individuals with four alleles; in the experimental group the population falls to 10 individuals in generations 20–24 and then recovers to 1000.",
        ["Bottleneck (population size history)"],["Number of alleles present","Expected heterozygosity","Population size"],WF+["Neutral alleles, no mutation."],
        "During the bottleneck expected heterozygosity is multiplied by (1 − 1/20)⁵ ≈ 0.77, a moderate loss, whereas rare alleles are frequently lost. After recovery heterozygosity declines again only slowly, and lost alleles cannot return without mutation (Nei, Maruyama & Chakraborty 1975).",
        ["Compare the proportional loss of heterozygosity and of alleles.","Check the harmonic-mean effective size in the theory panel."],plots=["n_alleles","H_exp","N"]))

E(8,"migration","Migration between isolated populations","wf_locus",
  {"demes":5,"N":100,"p0":[0.5,0.5],"migration_model":"island","m":0.0},
  [G("isolated","Isolated (m = 0)","control"),G("m001","m = 0.001 (Nm = 0.1)",m=0.001),G("m01","m = 0.01 (Nm = 1)",m=0.01),G("m1","m = 0.1 (Nm = 10)",m=0.1)],10,500,1008,
  guide("Measure how gene flow counteracts the divergence of populations by drift.",
        "How much migration is needed to prevent local populations from becoming genetically different?",
        "Five demes of 100 individuals, all starting at p = 0.5; island model of migration.",["Migration rate m"],["Allele frequency in each deme","G_ST","Metapopulation frequency"],
        WF+["Island model: migrants are spread equally among the other demes; neutral alleles."],
        "Without migration each deme drifts independently towards fixation of A1 or A2, so G_ST approaches 1. With migration, differentiation levels off near F_ST ≈ 1/(1 + 4Nm) (Wright 1931): about 0.71, 0.20 and 0.024 for Nm = 0.1, 1 and 10. Roughly one migrant per generation is enough to prevent fixation of different alleles in different demes.",
        ["Plot the allele frequencies of all demes for each group.","Compare the late-generation G_ST with the island-model approximation."],level="undergraduate",plots=["p","G_ST"]))

Q = ["Individual-based model; additive, unlinked loci; normally distributed environmental effects.","Constant population size (fixed demography)."]
E(9,"directional-selection","Directional selection on a quantitative trait","quantitative",
  {"N":500,"loci":50,"VG0":1.0,"VE":1.0,"selection":"directional","beta":0.3},
  [G("none","No selection","control",selection="none"),G("directional","Directional (β = 0.3)")],10,60,1009,
  guide("Follow the response of a polygenic trait to selection favouring larger values.",
        "How fast does the mean phenotype change under directional selection, and what limits the response?",
        "500 individuals, 50 loci, V_A = V_E = 1 (h² = 0.5); fitness W = exp(βz).",["Selection strength β"],["Mean phenotype","Additive variance","Selection differential","h²S and the observed response"],Q,
        "For W = exp(βz) and a normal phenotype the selection differential is S = βV_P and the expected response is R = V_Aβ ≈ 0.3 per generation at the start. The response slows as alleles approach fixation and V_A declines. The mean phenotype cannot exceed the value reached when all + alleles are fixed (see theory panel).",
        ["Compare the observed response with h²S each generation (Analysis ▸ Breeder's equation).","Follow V_A in both groups."],level="undergraduate",plots=["z_mean","V_A","S"]))

E(10,"stabilizing-selection","Stabilizing selection","quantitative",
  {"N":500,"loci":50,"VG0":1.0,"VE":1.0,"selection":"stabilizing","theta":0.0,"omega":1.0},
  [G("none","No selection","control",selection="none"),G("stabilizing","Stabilizing (ω = 1)")],10,100,1010,
  guide("Observe the effect of selection against extreme phenotypes.",
        "What happens to the mean and to the variance of a trait when intermediate phenotypes are favoured?",
        "Population mean already at the optimum θ = 0; Gaussian fitness of width ω = 1.",["Presence of stabilizing selection"],["Mean phenotype","Phenotypic and additive variance","Quadratic selection gradient γ"],Q,
        "The mean stays near θ. The variance decreases faster than under drift alone: selection first creates negative linkage disequilibrium among loci (Bulmer effect), then removes alleles. The quadratic gradient γ is expected to be negative.",
        ["Compare V_A with the drift-only expectation shown for the control.","Inspect γ over time."],level="undergraduate",plots=["V_A","V_P","gamma","z_mean"]))

E(11,"disruptive-selection","Disruptive selection","quantitative",
  {"N":500,"loci":50,"VG0":1.0,"VE":1.0,"selection":"disruptive","theta":0.0,"omega":1.0,"disruptive_c":0.8},
  [G("none","No selection","control",selection="none"),G("disruptive","Disruptive (c = 0.8, ω = 1)")],10,100,1011,
  guide("Observe the effect of selection against intermediate phenotypes.",
        "Does favouring both extremes increase variation, and is the population mean stable?",
        "Mean at θ = 0; fitness 1 − c·exp(−(z−θ)²/(2ω²)).",["Presence of disruptive selection"],["Phenotypic and additive variance","Quadratic selection gradient γ","Phenotype distribution"],Q,
        "The quadratic gradient γ is expected to be positive. Disruptive selection builds positive associations among + alleles, which transiently raises V_A (the reverse of the Bulmer effect). The mean at θ is an unstable point: once it drifts to one side, selection pushes it further. In a single randomly mating population with additive loci this does not produce two separate species.",
        ["Compare V_A with the control.","Look at the phenotype distribution at several generations."],level="advanced",plots=["V_A","gamma","z_mean","phenotypes"]))

E(12,"quantitative-trait","Evolution of a quantitative trait: the breeder's equation","quantitative",
  {"N":500,"loci":40,"VG0":1.0,"VE":1.0,"selection":"truncation","truncation_fraction":0.2},
  [G("h2_05","Heritability 0.5 (V_E = 1)","control"),G("h2_025","Heritability 0.25 (V_E = 3)",VE=3.0)],10,30,1012,
  guide("Test the breeder's equation R = h²S in an artificial selection experiment.",
        "Does heritability predict how much the mean responds to truncation selection?",
        "Only the top 20 % of phenotypes reproduce each generation; V_A = 1 in both groups.",["Heritability (through V_E)"],["Mean phenotype","Selection differential S","Response R","Realised heritability"],Q,
        "With 20 % selected, the selection intensity is i ≈ 1.40, so the first-generation response is expected to be h²iσ_P ≈ 0.99 (h² = 0.5) and ≈ 0.70 (h² = 0.25). The cumulative response divided by the cumulative selection differential (realised heritability) estimates h². Over generations V_A and h² decline (Bulmer effect, fixation), and the response slows towards a plateau.",
        ["Use Analysis ▸ Breeder's equation to compare R with h²S and with cov(w, A).","Compute realised heritability for each group."],level="undergraduate",plots=["z_mean","h2","S"]))

E(13,"environmental-change","Environmental change, adaptation and extinction","quantitative",
  {"N":500,"demography":"regulated","R0":1.5,"K":500,"loci":200,"VG0":0.4,"VE":0.6,"selection":"stabilizing","theta":0.0,"omega":3.0,"theta_rate":0.0},
  [G("stable","Stable environment","control"),G("k005","Optimum moves 0.05 per generation",theta_rate=0.05),G("k01","Optimum moves 0.10 per generation",theta_rate=0.1),G("k02","Optimum moves 0.20 per generation",theta_rate=0.2)],10,150,1013,
  guide("See whether a population can track a continuously changing environment.",
        "Is there a maximum rate of environmental change beyond which adaptation fails and the population goes extinct?",
        "Population at carrying capacity, well adapted (z̄ = θ = 0); then the optimum θ moves at a constant rate.",
        ["Rate of change of the optimum"],["Population size","Mean phenotype and lag behind θ","Additive variance","Extinction"],
        ["Individual-based model with density-dependent growth; absolute fitness depends on the distance to θ.","Additive unlinked loci; no mutation, so the trait cannot exceed the value reached when all + alleles are fixed."],
        "The mean phenotype lags behind the moving optimum. The infinite-population theory predicts persistence when the rate is below a critical value k_c (shown in the theory panel, ≈ 0.11 for these parameters) and decline when it is above. Finite populations, loss of V_A and the limit of the standing variation make extinction more likely than the theory predicts.",
        ["Compare population size trajectories between groups.","Measure the lag θ − z̄ late in the run."],level="advanced",plots=["N","z_mean","theta","V_A"]))

E(14,"competition","Competition between two populations","competition",
  {"N1_0":20,"N2_0":20,"lambda1":2.0,"lambda2":2.0,"a11":0.002,"a22":0.002,"a12":0.001,"a21":0.001},
  [G("coexist","Weak interspecific competition","control"),G("exclusion","Population 1 is the stronger competitor",a21=0.003),G("priority","Strong mutual competition",a12=0.003,a21=0.003)],20,150,1014,
  guide("Explore how intra- and interspecific competition decide coexistence or exclusion.",
        "Under which conditions can two populations sharing resources coexist?",
        "Both populations start with 20 individuals and have the same growth factor and the same self-limitation.",
        ["Interspecific competition coefficients α₁₂, α₂₁"],["Population sizes","Relative frequency of population 1","Extinctions"],
        ["Leslie–Gower model with Poisson demographic noise; no evolution within populations."],
        "When each population limits itself more than it limits the other, both can invade and they coexist. When only population 1 can invade, it excludes population 2. When interspecific competition is strong in both directions, the outcome depends on which population becomes more abundant first (priority effect); with equal starting sizes, chance decides. The theory panel gives the invasion criteria.",
        ["Count replicates in which each population went extinct.","Compare the final frequencies of population 1 among replicates in the 'strong mutual competition' group."],plots=["N1","N2","freq1"]))

E(15,"replicate-variability","Replicate experiments and stochastic variability","wf_locus",
  {"N":100,"p0":[0.5,0.5]},[G("replicates","Neutral, N = 100","control")],50,200,1015,
  guide("Quantify the variability among replicate populations with identical starting conditions.",
        "Why do identical experiments give different results, and how many replicates are needed to estimate an average?",
        "50 replicate populations of 100 individuals, identical except for their random seed stream.",["None (replication only)"],["Distribution of p among replicates","Mean and confidence interval of p"],
        WF+["Neutral alleles; each replicate has an independent, recorded random-number stream."],
        "The mean of p over replicates stays close to 0.5, while individual trajectories spread out: the variance among replicates is expected to be p₀q₀[1 − (1 − 1/(2N))ᵗ] ≈ 0.16 at generation 200. The confidence interval of the mean narrows roughly as 1/√(number of replicates).",
        ["In Analysis, summarise p at generations 20, 100 and 200.","Compare the observed variance with the theoretical variance curve."],plots=["p","H_exp"]))

E(16,"drift-versus-selection","Genetic drift versus natural selection","wf_locus",
  {"N":200,"p0":[0.1,0.9],"s":0.01,"h":0.5},
  [G("n20","N = 20 (Ns = 0.2)","control",N=20),G("n200","N = 200 (Ns = 2)"),G("n2000","N = 2000 (Ns = 20)",N=2000)],20,1500,1016,
  guide("Find when random drift overrides natural selection.",
        "Does a beneficial allele always spread? How does the answer depend on population size?",
        "A1 at 10 % with a 1 % advantage (additive).",["Population size N (with constant s)"],["Frequency of A1","Fixation probability"],
        WF+["No mutation."],
        "When Ns ≪ 1 selection is nearly invisible and A1 behaves almost like a neutral allele (fixation probability close to p₀ = 0.1). When Ns ≫ 1 selection dominates and A1 fixes in most replicates. Kimura's diffusion approximation gives the expected fixation probability for each group (theory panel).",
        ["Use Analysis ▸ Fixation and compare observed proportions (with confidence intervals) with Kimura's values.","Increase the number of replicates and see how the intervals shrink."],level="undergraduate",plots=["p"]))

E(17,"moran-vs-wright-fisher","Moran process versus Wright–Fisher reproduction","moran",
  {"N":100,"p0":0.5,"scheme":"moran"},
  [G("wf","Wright–Fisher","control",scheme="wright_fisher"),G("moran","Moran process")],30,300,1017,
  guide("Compare two standard models of reproduction in a finite population.",
        "Does drift proceed at the same speed with overlapping generations (Moran) as with discrete generations (Wright–Fisher)?",
        "100 haploid individuals, two neutral alleles at equal frequency.",["Reproduction scheme"],["Frequency of A","Heterozygosity"],
        ["Neutral, haploid, constant size; a Moran 'generation' is N birth–death events."],
        "Per generation, the Moran process loses heterozygosity about twice as fast as Wright–Fisher (E[H] ≈ H₀e^{−2t/N} versus H₀(1 − 1/N)ᵗ): its effective size is N/2. Both theoretical curves are exact expectations shown in the theory panel.",
        ["Compare mean heterozygosity of the two groups with the theory.","Estimate N_e with Analysis ▸ Effective size."],level="undergraduate",plots=["H","p"]))

E(18,"linkage-disequilibrium","Recombination and the decay of linkage disequilibrium","multilocus",
  {"N":2000,"loci":2,"r":0.05,"p0":0.5,"initial_ld":"coupling","selected_locus":0},
  [G("r005","r = 0.05","control"),G("r02","r = 0.2",r=0.2),G("r05","r = 0.5 (unlinked)",r=0.5)],5,40,1018,
  guide("Measure how recombination breaks down associations between loci.",
        "How fast does linkage disequilibrium disappear, and how does this depend on the distance between loci?",
        "Every chromosome carries either 1–1 or 0–0 (maximal disequilibrium D = 0.25).",["Recombination fraction r"],["Linkage disequilibrium D","r²"],
        ["Neutral loci; large population (drift small).","No crossover interference."],
        "D is expected to decay geometrically, D_t = D₀(1 − r)ᵗ (Robbins 1918): halving each generation for unlinked loci, much more slowly for tightly linked loci. Allele frequencies do not change.",
        ["Compare D with the theoretical curve in each group.","Plot ln D against generation and estimate the slope."],level="undergraduate",plots=["D_adj","r2_adj"]))

E(19,"hitchhiking","Genetic hitchhiking (selective sweep)","multilocus",
  {"N":500,"loci":11,"r":0.005,"p0":0.5,"selected_locus":6,"selected_p0":0.001,"s":0.2,"h":0.5},
  [G("neutral","No selection","control",s=0.0),G("sweep","Selected allele at locus 6 (s = 0.2)")],20,200,1019,
  guide("Observe the effect of a spreading beneficial mutation on linked neutral variation.",
        "Does selection at one locus change genetic diversity at nearby neutral loci?",
        "A single copy of a favoured allele at the central locus (6), on one random chromosome; neutral loci at p = 0.5; 0.5 % recombination between adjacent loci.",
        ["Selection at locus 6"],["Heterozygosity at each locus","Haplotype diversity","Linkage disequilibrium with the selected locus"],
        ["Individual-based Wright–Fisher; one selected locus, all others neutral; no mutation."],
        "When the favoured allele fixes, neutral alleles that happened to be on its original chromosomes rise in frequency with it, so diversity is reduced most at loci closely linked to the selected locus and less with increasing recombination distance (Maynard Smith & Haigh 1974). A single new beneficial copy is lost by drift in most replicates (Kimura's fixation probability, theory panel, ≈ 0.18); in those replicates no sweep occurs.",
        ["Compare heterozygosity profiles along the chromosome between groups at the end of the run.","Separate replicates where the selected allele fixed from those where it was lost (Analysis ▸ Fixation)."],level="advanced",plots=["H_exp","H_hap","D_sel"]))

E(20,"sexual-selection","Sexual selection by female choice (Fisherian process)","sexual_selection",
  {"N":5000,"t0":0.2,"p0":0.1,"s":0.2,"a":3.0,"r":0.5},
  [G("p010","Preference P2 at 10 %","control"),G("p025","Preference P2 at 25 %",p0=0.25),G("p050","Preference P2 at 50 %",p0=0.5)],5,300,1020,
  guide("See how female preferences can maintain a costly male ornament.",
        "Can an ornament that reduces male survival spread? What role does the frequency of the preference play?",
        "Ornament allele T2 at 20 %; preference allele P2 at 10, 25 or 50 %; T2 males survive with probability 0.8; P2 females are 3 times more likely to choose a T2 male.",
        ["Initial frequency of the preference"],["Ornament frequency t","Preference frequency p","Linkage disequilibrium D(T, P)"],
        ["Kirkpatrick's (1982) haploid two-locus model; no direct cost of choice; unlinked loci."],
        "Kirkpatrick's model predicts a line of equilibria: below p ≈ 0.125 the ornament is lost, above p ≈ 0.3 it fixes, and in between it settles at an intermediate frequency on the line. Mate choice creates a positive association (D > 0) between ornament and preference, so the preference changes indirectly when the ornament is selected. Drift moves populations along the line.",
        ["Plot t against p (phase plot) with the line of equilibria.","Follow D over time."],level="advanced",plots=["t","p","D"]))

E(21,"cline","Clines along an environmental gradient","spatial",
  {"width":40,"height":4,"K":100,"R0":2.0,"m":0.4,"gradient":"step","s_max":0.02,"p0":0.5},
  [G("weak","Weak selection (s = 0.02)","control"),G("strong","Strong selection (s = 0.08)",s_max=0.08)],4,400,1021,
  guide("Observe local adaptation in a landscape where selection changes abruptly in space.",
        "How do dispersal and local selection together shape the geographic pattern of allele frequencies?",
        "A strip of 40 × 4 cells; A1 is favoured on the right half and disfavoured on the left half.",["Strength of local selection"],["Cline (frequency of A1 by column)","Mean fitness","Differentiation"],
        ["Stepping-stone dispersal to 4 neighbours; local Beverton–Holt growth; random mating within cells."],
        "A cline forms with its centre at the habitat boundary. Its width is set by the balance of dispersal and selection; the diffusion approximation predicts a width of σ√(6/s) ≈ 7.7 cells for s = 0.02 and ≈ 3.9 cells for s = 0.08 (Haldane 1948; Slatkin 1973), so stronger selection gives a steeper cline.",
        ["Compare the cline profile with the deterministic lattice.","Estimate the width as 1/(maximum slope) of the profile."],level="undergraduate",plots=["cline","p_map"]))

E(22,"range-expansion","Range expansion and gene surfing","spatial",
  {"width":60,"height":20,"K":30,"R0":2.0,"m":0.3,"initial_range":"left_edge","p0":0.5},
  [G("expansion","Expansion from the left edge","control")],3,200,1022,
  guide("Watch a population colonise an empty landscape and follow neutral genetic diversity during the expansion.",
        "What happens to neutral genetic variation at the front of an expanding population?",
        "Only the leftmost column is occupied at first; two neutral alleles at equal frequency.",["None (descriptive experiment)"],["Range front","Density map","Allele frequency map","G_ST"],
        ["Neutral alleles; stepping-stone dispersal; local density regulation."],
        "The front advances at a roughly constant speed; the Fisher–KPP approximation gives about √(2 ln R₀ · σ²) ≈ 0.46 cells per generation. Small numbers of individuals at the front cause strong drift: alleles can 'surf' to high frequency and form sectors in the allele map, and differentiation among cells rises (Edmonds, Lillie & Cavalli-Sforza 2004).",
        ["Measure the front speed from the 'Range front' series.","Look at the allele frequency map at several generations."],level="advanced",plots=["front","p_map","density_map","G_ST"]))

E(23,"secondary-contact","Isolation by a barrier and secondary contact","spatial",
  {"width":30,"height":10,"K":50,"R0":2.0,"m":0.2,"barrier":True,"initial_pattern":"secondary_contact"},
  [G("contact","Barrier removed at generation 100","control")],3,300,1023,
  guide("Observe gene flow before and after a geographic barrier disappears.",
        "How do two populations that were isolated mix once the barrier is removed?",
        "A1 fixed in the left half, A2 in the right half, separated by an uninhabitable column; the barrier is removed at generation 100 (scheduled intervention).",
        ["Presence of the barrier (changed during the run)"],["Allele frequency map","Cline","Mean heterozygosity"],
        ["Neutral alleles; stepping-stone dispersal; migrants entering the barrier die."],
        "While the barrier stands, no genes cross and the two halves stay fixed for different alleles. After removal, a neutral cline forms and widens over time (its width grows roughly in proportion to σ√t), and local heterozygosity rises near the contact zone.",
        ["Compare the allele map just before and well after generation 100.","Follow mean local heterozygosity."],level="undergraduate",plots=["cline","p_map","H_S"]),
  interventions=[{"generation":100,"parameter":"barrier","value":False,"note":"Barrier removed"}])
print("ok")
