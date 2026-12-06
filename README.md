# A Simple Introduction to NL-SHADE-LBC

This project aims to study the paper, implement the algorithm, and prepare a presentation explaining it. The project currently contains an algorithm introduction; implementation and experiments have not started yet.

## What problem does the algorithm solve?

Suppose we want to find values for several variables that minimize a function. For example, the minimum of `f(x, y) = x^2 + y^2` occurs at `x = y = 0`. Real problems often involve many variables, making the best solution much harder to find.

**NL-SHADE-LBC is an optimization algorithm for continuous variables.** It only needs objective function values and does not use derivatives. The paper considers single-objective problems with lower and upper bounds on each variable. The method is stochastic and does not guarantee that it will find the global optimum.

## The basic idea: improve several solutions at once

The method belongs to the **Differential Evolution (DE)** family. It starts with a set of random candidate solutions called a **population**. Each candidate is a vector containing values for all the variables.

To create a new candidate, the algorithm uses differences between existing solutions. It then compares the new candidate with the current solution and keeps the better one.

## What happens during one iteration?

1. **Sort the population:** Rank candidates by their objective values; lower is better.
2. **Sample parameters:** Choose `F` and `Cr` using a memory of previously successful parameter values.
3. **Mutation:** Construct a new vector using the current solution, a good solution, and the difference between two other solutions.
4. **Crossover:** Combine components of the current solution and the new vector, taking at least one component from the new vector.
5. **Handle bounds:** Retry candidate generation up to 100 times when bounds are violated. If necessary, repair an invalid component by placing it halfway between the corresponding component of the current solution and the violated bound. This is called **midpoint repair**.
6. **Selection:** If the trial solution is better, it replaces the current solution. Record the successful parameters and add the replaced solution to the **archive**.
7. **Update:** Update the parameter memory and reduce the population size and archive capacity.

This process continues until the **function evaluation budget**, the allowed number of objective function evaluations, is exhausted. The algorithm returns the best solution found.

The main mutation rule, called **current-to-pbest**, is:

```text
v = x + F * (x_pbest - x) + F * (x_r1 - x_r2)
```

Here, `x` is the current solution and `v` is the new vector. The first difference moves the search toward a good candidate (`x_pbest`); the second introduces a varied search direction. The algorithm selects `x_r1` from the population and `x_r2` from either the population or the archive.

## What makes NL-SHADE-LBC different?

Its full name is **Non-Linear population size reduction Success-History Adaptive Differential Evolution with Linear Bias Change**. The name highlights three main ideas:

- **SHADE: learn from successful parameters.** `F` controls the scale of the differences used in mutation, while `Cr` controls the probability of taking each component from the new vector. Successful parameter values are summarized in memory, with larger improvements receiving more weight. Future parameter values are sampled using this memory.
- **NL: reduce the population nonlinearly.** As the evaluation budget is consumed, weaker candidates are gradually removed. The aim is to begin with a broader search and continue with a smaller population. The reduction rate is not constant.
- **LBC: change the bias of parameter adaptation.** A generalized **Lehmer mean** summarizes successful parameter values. Its preference for smaller or larger values changes as the search progresses. Both the successful values and the stage of the search therefore affect memory updates. LBC refers to this changing bias, rather than a direct linear change in `F` or `Cr` themselves.

A few other details matter:

- **Archive:** Stores replaced solutions so they can contribute to new search directions. When the archive is nonempty, `x_r2` is selected from it with a probability of 50%. Once the archive is full, replacement depends on solution quality and random selection.
- **Rank-based selection:** When `x_r2` is selected from the population, better candidates have a higher selection probability. This preference does not apply when selecting from the archive.
- **Choosing a good guide:** `x_pbest` is not necessarily the best candidate. It is selected from a group of top candidates. This group grows from 20% to 30% of the population and contains at least two candidates.

## What results does the paper report?

The paper evaluates the method on 12 CEC 2022 functions in 10 and 20 dimensions, using 30 independent runs. In the Friedman ranking, it achieves the best rank among the compared methods for the 10-dimensional setting and overall; MLS-LSHADE ranks better in the 20-dimensional setting. These results have not yet been reproduced in this project.

## Reference

Vladimir Stanovov, Shakhnaz Akhmedova, Eugene Semenkin (2022). *NL-SHADE-LBC algorithm with linear parameter adaptation bias change for CEC 2022 Numerical Optimization*. IEEE Congress on Evolutionary Computation.

[Read the paper via DOI](https://doi.org/10.1109/CEC55065.2022.9870295)

This introduction is based on Sections II-IV of the paper. A precise implementation will require a separate review of its equations and pseudocode.
