# Book list for the scope topics: decisions and hand-over note

Date: 12 December 2026
Project: "A Low-Cost, Highly Controlled AI Pipeline for Educational Video Generation" (graduation project)

This file is the summary of a conversation. We read it first. Then the work goes on on another computer, with another Claude. That Claude must be able to start from where we stopped by reading this file.

(Translated from the Turkish original, `archive/tr/kitap_listesi_kararlar.md`. Since 12 December 2026 the team works in English.)

---

## 1. Short context for a new Claude

- The project is a pipeline that makes 1–2 minute vertical (9:16) teaching videos with Manim for quantitative subjects.
- The topics in scope are in the file `kapsam_konular.xlsx` (scope topics). There are 165 topics, with priorities A, B, C and D.
  - A: core topics (mathematics, physics, algorithms).
  - B: the second ring (ML, signal processing, differential equations, abstract algebra, puzzles...).
  - C: mathematical models from biology, chemistry, engineering and economics.
  - D: topics put aside because they need 3D.
- Working preferences:
  - Short, clear, simple sentences. (At the time of writing the team spoke Turkish; now English.)
  - Do not fill gaps or invent. Ask before assuming anything the user did not say.
  - The user decides. You make proposals.
  - The pipeline itself (prompts, narration, the texts on screen) is in English.
- The project's general memory is in `proje_hafizasi.md` (project memory). This file was not added to that memory.

## 2. What was asked

The user asked for this:

1. List English books that cover every topic in `kapsam_konular.xlsx`.
2. The books should overlap as little as possible: they should not cover each other's topics.
3. It is best if the books are free PDFs on the internet. To be ethical, legal free sources are preferred.

## 3. Decisions taken

### 3.1 The no-overlap rule

- **Every topic is tied to one book only.** The list was built on this rule.
- When two books teach the same topic, the topic was written under only one of them. The related part of the other book is given in the "Note" column. Example: Sorting is tied to B15. Quick sort and heap sort are also in B16; the Note says so.
- Where possible, one book or one series was chosen for a field:
  - Calculus: OpenStax Calculus 1–3 (B01–B03)
  - Physics: OpenStax University Physics 1–3 (B12–B14)
  - Linear algebra: Interactive Linear Algebra (B04)
  - Probability: Blitzstein and Hwang (B05); statistics: OpenIntro (B06)
  - Number theory and abstract algebra: Judson (B10)
  - Discrete mathematics: Levin (B09)
  - Algorithms: Competitive Programmer's Handbook (B15) and Open Data Structures (B16)
  - Biology models: Chasnov (B30)

### 3.2 The free-and-legal rule

- All 35 books on the list are legally free.
- Most are openly licensed (CC BY, CC BY-SA, CC BY-NC-SA, GNU FDL). They can be downloaded legally.
- No pirated source was put on the list.
- Books that are free but not fully openly licensed:
  - **B05 Blitzstein:** The authors offer a free web version, but the PDF cannot be downloaded.
  - **B22 Berkeley numerical methods:** Web version only.
  - **B29 Bézier:** Web book only.
  - **B25 Smart (cryptography):** The copyright went back to the author, who published the book for free. The link goes to a copy on a university page.
  - **B32 Åström and Murray (control):** Free with the publisher's permission, for personal use only.
  - **B24 MacKay:** Free with the author's and publisher's permission, for reading on screen.
  - **B15 Laaksonen** and **B19 ISLR:** Free on the authors' own sites.

### 3.3 Coverage

The coverage of each topic is one of three values:

- **Full:** The book teaches the topic. 147 topics.
- **Partial:** The book teaches part of the topic, or we could not be fully sure. 10 topics.
- **Gap:** No suitable free book was found. 8 topics.

### 3.4 Not done (on purpose)

- **No chapter numbers were given.** The books were not opened one by one. Writing chapter numbers risked inventing them.
- No lecture notes or papers were proposed for the gap topics. The list has books only.

## 4. Book list (35 books)

| Code | Book | Author(s) | Topics (No) | Access | License | Link |
|---|---|---|---|---|---|---|
| B01 | Calculus Volume 1 | Gilbert Strang, Edwin Herman (OpenStax) | 1, 2, 3, 4, 5, 7, 8, 157, 159, 160 | Free PDF + web | CC BY-NC-SA 4.0 | https://openstax.org/details/books/calculus-volume-1 |
| B02 | Calculus Volume 2 | Gilbert Strang, Edwin Herman (OpenStax) | 6, 143 | Free PDF + web | CC BY-NC-SA 4.0 | https://openstax.org/details/books/calculus-volume-2 |
| B03 | Calculus Volume 3 | Gilbert Strang, Edwin Herman (OpenStax) | 112, 152, 155, 156, 158 | Free PDF + web | CC BY-NC-SA 4.0 | https://openstax.org/details/books/calculus-volume-3 |
| B04 | Interactive Linear Algebra | Dan Margalit, Joseph Rabinoff | 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 36, 151, 153, 154 | Free PDF + web | GNU FDL | https://textbooks.math.gatech.edu/ila/ |
| B05 | Introduction to Probability (2nd ed.) | Joseph K. Blitzstein, Jessica Hwang | 19, 20, 21, 22, 23, 24, 25, 26, 27, 30, 150 | Free web (no PDF download) | Free with the authors' permission | http://probabilitybook.net |
| B06 | OpenIntro Statistics (4th ed.) | David Diez, Mine Çetinkaya-Rundel, Christopher Barr | 28, 29 | Free PDF | CC BY-SA | https://www.openintro.org/book/os/ |
| B07 | Elementary College Geometry | Henry Africk | 31, 33, 34, 35, 39 | Free PDF | CC BY-NC-SA 4.0 | https://academicworks.cuny.edu/ny_oers/44/ |
| B08 | Algebra and Trigonometry 2e | Jay Abramson (OpenStax) | 32, 37, 38, 40, 41, 42, 43, 44 | Free PDF + web | CC BY 4.0 | https://openstax.org/details/books/algebra-and-trigonometry-2e |
| B09 | Discrete Mathematics: An Open Introduction | Oscar Levin | 45, 50, 51, 52, 53, 54 | Free PDF + web | CC BY-SA | https://discrete.openmathbooks.org/ |
| B10 | Abstract Algebra: Theory and Applications | Thomas W. Judson | 47, 48, 49, 123, 124, 125, 126, 127, 128 | Free PDF + web | GNU FDL | http://abstract.pugetsound.edu/ |
| B11 | A First Course in Complex Analysis | M. Beck, G. Marchesi, D. Pixton, L. Sabalka | 55, 56, 57 | Free PDF + web | Copyright with the authors, free distribution | https://matthbeck.github.io/complex.html |
| B12 | University Physics Volume 1 | S. J. Ling, J. Sanny, W. Moebs (OpenStax) | 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 84, 146, 162 | Free PDF + web | CC BY 4.0 | https://openstax.org/details/books/university-physics-volume-1 |
| B13 | University Physics Volume 2 | S. J. Ling, J. Sanny, W. Moebs (OpenStax) | 72, 73, 74, 75, 76, 77, 78, 79, 161 | Free PDF + web | CC BY 4.0 | https://openstax.org/details/books/university-physics-volume-2 |
| B14 | University Physics Volume 3 | S. J. Ling, J. Sanny, W. Moebs (OpenStax) | 69, 70, 71, 80, 81, 82, 83 | Free PDF + web | CC BY 4.0 | https://openstax.org/details/books/university-physics-volume-3 |
| B15 | Competitive Programmer's Handbook | Antti Laaksonen | 85, 86, 87, 90, 91, 92, 93 | Free PDF | Free on the author's site | https://cses.fi/book/book.pdf |
| B16 | Open Data Structures | Pat Morin | 88, 89 | Free PDF + web | CC BY | https://opendatastructures.org/ |
| B17 | Introduction to Theory of Computation | Anil Maheshwari, Michiel Smid | 122 | Free PDF | CC BY-SA 4.0 | https://cglab.ca/~michiel/TheoryOfComputation/ |
| B18 | Dive into Deep Learning | A. Zhang, Z. C. Lipton, M. Li, A. J. Smola | 94, 95, 96, 97, 98, 102, 103 | Free PDF + web | CC BY-SA 4.0 | https://d2l.ai/ |
| B19 | An Introduction to Statistical Learning (Python ed.) | G. James, D. Witten, T. Hastie, R. Tibshirani, J. Taylor | 99, 100, 101 | Free PDF | Free on the authors' site | https://www.statlearning.com/ |
| B20 | Think DSP | Allen B. Downey | 104, 106, 107 | Free PDF + web | CC BY-NC-SA 4.0 | https://greenteapress.com/wp/think-dsp/ |
| B21 | Notes on Diffy Qs | Jiří Lebl | 108, 109, 110, 111, 164 | Free PDF + web | CC BY-SA | https://www.jirka.org/diffyqs/ |
| B22 | Python Programming and Numerical Methods | Q. Kong, T. Siauw, A. Bayen | 113, 114 | Free web (Berkeley) | Free with the authors' permission | https://pythonnumericalmethods.studentorg.berkeley.edu/ |
| B23 | Algorithms for Optimization | Mykel J. Kochenderfer, Tim A. Wheeler | 115 | Free PDF | Creative Commons (MIT Press) | https://algorithmsbook.com/optimization/ |
| B24 | Information Theory, Inference, and Learning Algorithms | David J. C. MacKay | 116, 117 | Free PDF (for reading on screen) | Free with the author's/publisher's permission | https://www.inference.org.uk/itila/book.html |
| B25 | Cryptography: An Introduction (3rd ed.) | Nigel Smart | 118, 119 | Free PDF | Copyright back with the author, who published it free | https://www.cs.umd.edu/~waa/414-F11/IntroToCrypto.pdf |
| B26 | Lessons in Electric Circuits, Vol. IV – Digital | Tony R. Kuphaldt | 120, 121 | Free web + PDF | Design Science License | https://www.allaboutcircuits.com/textbook/digital/ |
| B27 | Lessons in Electric Circuits, Vol. II – AC | Tony R. Kuphaldt | 147 | Free web + PDF | Design Science License | https://www.allaboutcircuits.com/textbook/alternating-current/ |
| B28 | Mathematical Recreations and Essays | W. W. Rouse Ball | 131 | Free PDF (Gutenberg) | Public domain | https://www.gutenberg.org/ebooks/26839 |
| B29 | A Primer on Bézier Curves | Pomax (Mike Kamermans) | 133 | Free web book | Free online | https://pomax.github.io/bezierinfo/ |
| B30 | Mathematical Biology (lecture notes) | Jeffrey R. Chasnov | 135, 136, 137, 138, 139 | Free PDF | CC BY 3.0 HK | https://www.math.hkust.edu.hk/~machas/mathematical-biology.pdf |
| B31 | Chemistry 2e | P. Flowers, K. Theopold, R. Langley, W. R. Robinson (OpenStax) | 140, 141, 142 | Free PDF + web | CC BY 4.0 | https://openstax.org/details/books/chemistry-2e |
| B32 | Feedback Systems (2nd ed.) | Karl J. Åström, Richard M. Murray | 144 | Free PDF (personal use) | With Princeton UP's permission | https://fbsbook.org/ |
| B33 | Engineering Statics: Open and Interactive | Daniel W. Baker, William Haynes | 145 | Free PDF + web | CC BY-NC-SA 4.0 | https://engineeringstatics.org/ |
| B34 | Principles of Economics 3e | S. A. Greenlaw, D. Shapiro, D. MacDonald (OpenStax) | 148 | Free PDF + web | CC BY 4.0 | https://openstax.org/details/books/principles-economics-3e |
| B35 | Models in Microeconomic Theory | Martin J. Osborne, Ariel Rubinstein | 149 | Free PDF (open access) | CC BY-NC-ND 4.0 | https://www.openbookpublishers.com/product/1159 |

## 5. Topic → book mapping (165 topics)

The "Book" column is the code of the one book the topic is tied to. "—" means there is no book.

| No | Priority | Field | Topic | Book | Coverage | Note |
|---|---|---|---|---|---|---|
| 1 | A | Calculus | Limits | B01 | Full | — |
| 2 | A | Calculus | Derivatives | B01 | Full | — |
| 3 | A | Calculus | Applications of derivatives | B01 | Full | — |
| 4 | A | Calculus | Integrals | B01 | Full | — |
| 5 | A | Calculus | Area of a circle | B01 | Full | The ring method is taught with integrals; the visual proof itself is not in the book. |
| 6 | A | Calculus | Series | B02 | Full | — |
| 7 | A | Calculus | The number e | B01 | Full | Compound interest and the derivative of e^x. |
| 8 | A | Calculus | L'Hôpital's rule | B01 | Full | — |
| 9 | A | Linear Algebra | Vectors | B04 | Full | — |
| 10 | A | Linear Algebra | Matrix = transformation | B04 | Full | — |
| 11 | A | Linear Algebra | Matrix multiplication | B04 | Full | — |
| 12 | A | Linear Algebra | Determinant | B04 | Full | — |
| 13 | A | Linear Algebra | Gaussian elimination | B04 | Full | — |
| 14 | A | Linear Algebra | Systems of linear equations | B04 | Full | — |
| 15 | A | Linear Algebra | Dot product | B04 | Full | — |
| 16 | A | Linear Algebra | Inverse matrix, rank, null space | B04 | Full | — |
| 17 | A | Linear Algebra | Eigenvectors and eigenvalues | B04 | Full | — |
| 18 | A | Linear Algebra | Change of basis | B04 | Full | — |
| 19 | A | Probability and Statistics | Basic probability | B05 | Full | — |
| 20 | A | Probability and Statistics | Conditional probability and Bayes | B05 | Full | — |
| 21 | A | Probability and Statistics | Probability trees | B05 | Full | — |
| 22 | A | Probability and Statistics | Paradoxes | B05 | Full | — |
| 23 | A | Probability and Statistics | Distributions | B05 | Full | — |
| 24 | A | Probability and Statistics | Central limit theorem | B05 | Full | — |
| 25 | A | Probability and Statistics | Expected value and spread | B05 | Full | — |
| 26 | A | Probability and Statistics | Law of large numbers | B05 | Full | — |
| 27 | A | Probability and Statistics | π by Monte Carlo | B05 | Partial | The law of large numbers and simulation are there; the π example may not be taught on its own. |
| 28 | A | Probability and Statistics | Correlation and regression | B06 | Full | — |
| 29 | A | Probability and Statistics | Hypothesis testing | B06 | Full | — |
| 30 | A | Probability and Statistics | Bivariate normal distribution | B05 | Full | — |
| 31 | A | Geometry and Trigonometry | Pythagoras | B07 | Full | — |
| 32 | A | Geometry and Trigonometry | Unit circle | B08 | Full | — |
| 33 | A | Geometry and Trigonometry | Angles | B07 | Full | — |
| 34 | A | Geometry and Trigonometry | Areas | B07 | Full | — |
| 35 | A | Geometry and Trigonometry | Similarity and Thales | B07 | Full | — |
| 36 | A | Geometry and Trigonometry | Geometric transformations | B04 | Partial | Rotation and reflection are there as matrices; translation and symmetry are not. |
| 37 | A | Geometry and Trigonometry | Conic sections (2D) | B08 | Full | — |
| 38 | A | Geometry and Trigonometry | Law of sines and law of cosines | B08 | Full | — |
| 39 | A | Geometry and Trigonometry | Diagonal of a box | B07 | Full | — |
| 40 | A | Algebra and Functions | Function transformations | B08 | Full | — |
| 41 | A | Algebra and Functions | Completing the square | B08 | Full | — |
| 42 | A | Algebra and Functions | Polynomials | B08 | Full | — |
| 43 | A | Algebra and Functions | Exponentials and logarithms | B08 | Full | — |
| 44 | A | Algebra and Functions | Sequences | B08 | Full | — |
| 45 | A | Algebra and Functions | Induction | B09 | Full | — |
| 46 | A | Algebra and Functions | Inequalities | — | Gap | No suitable free book found for the geometric proof of AM-GM. |
| 47 | A | Number Theory and Discrete Mathematics | Primes | B10 | Full | — |
| 48 | A | Number Theory and Discrete Mathematics | Greatest common divisor | B10 | Full | — |
| 49 | A | Number Theory and Discrete Mathematics | Modular arithmetic | B10 | Full | — |
| 50 | A | Number Theory and Discrete Mathematics | Fibonacci and the golden ratio | B09 | Full | — |
| 51 | A | Number Theory and Discrete Mathematics | Pascal's triangle | B09 | Full | — |
| 52 | A | Number Theory and Discrete Mathematics | Counting | B09 | Full | — |
| 53 | A | Number Theory and Discrete Mathematics | Other | B09 | Full | Pigeonhole principle, sets, Venn diagrams. The binary system is in B26. |
| 54 | A | Number Theory and Discrete Mathematics | Euler's formula V−E+F=2 | B09 | Full | — |
| 55 | A | Complex Numbers | The complex plane | B11 | Full | — |
| 56 | A | Complex Numbers | Euler's formula | B11 | Full | — |
| 57 | A | Complex Numbers | The n-th roots of unity | B11 | Full | — |
| 58 | A | Physics: Classical Mechanics | Kinematics | B12 | Full | — |
| 59 | A | Physics: Classical Mechanics | Newton's laws | B12 | Full | — |
| 60 | A | Physics: Classical Mechanics | Circular motion | B12 | Full | — |
| 61 | A | Physics: Classical Mechanics | Work and energy | B12 | Full | — |
| 62 | A | Physics: Classical Mechanics | Momentum | B12 | Partial | Collisions are there; the π-counting blocks are not. |
| 63 | A | Physics: Classical Mechanics | Torque and equilibrium | B12 | Full | — |
| 64 | A | Physics: Classical Mechanics | Oscillations | B12 | Full | — |
| 65 | A | Physics: Classical Mechanics | Gravitation | B12 | Full | — |
| 66 | A | Physics: Waves and Optics | Types of waves | B12 | Full | — |
| 67 | A | Physics: Waves and Optics | Wave phenomena | B12 | Full | — |
| 68 | A | Physics: Waves and Optics | Doppler effect | B12 | Full | — |
| 69 | A | Physics: Waves and Optics | Interference | B14 | Full | — |
| 70 | A | Physics: Waves and Optics | Path of light | B14 | Full | — |
| 71 | A | Physics: Waves and Optics | Lenses and mirrors | B14 | Full | — |
| 72 | A | Physics: Electricity and Magnetism | Electrostatics | B13 | Full | — |
| 73 | A | Physics: Electricity and Magnetism | Circuits | B13 | Full | — |
| 74 | A | Physics: Electricity and Magnetism | Magnetism | B13 | Full | — |
| 75 | A | Physics: Thermodynamics | Kinetic theory | B13 | Full | — |
| 76 | A | Physics: Thermodynamics | Gas laws | B13 | Full | — |
| 77 | A | Physics: Thermodynamics | Speed distribution | B13 | Full | — |
| 78 | A | Physics: Thermodynamics | Entropy | B13 | Full | — |
| 79 | A | Physics: Thermodynamics | Heat conduction (1D) | B13 | Full | — |
| 80 | A | Physics: Modern Physics | Special relativity | B14 | Full | — |
| 81 | A | Physics: Modern Physics | Radioactive decay | B14 | Full | — |
| 82 | A | Physics: Modern Physics | Bohr model | B14 | Full | — |
| 83 | A | Physics: Modern Physics | Photoelectric effect | B14 | Full | — |
| 84 | A | Physics: Fluids | Simple fluids | B12 | Full | — |
| 85 | A | Algorithms and Data Structures | Searching | B15 | Full | — |
| 86 | A | Algorithms and Data Structures | Sorting | B15 | Full | Bubble, merge, counting sort. Quick sort and heap sort are in B16. |
| 87 | A | Algorithms and Data Structures | Techniques | B15 | Full | — |
| 88 | A | Algorithms and Data Structures | Data structures | B16 | Full | — |
| 89 | A | Algorithms and Data Structures | Trees | B16 | Full | BST, heap. The string trie is in B15. |
| 90 | A | Algorithms and Data Structures | Recursion | B15 | Full | Backtracking (N-queens). Hanoi is in B28. |
| 91 | A | Algorithms and Data Structures | Graph algorithms | B15 | Full | — |
| 92 | A | Algorithms and Data Structures | Dynamic programming | B15 | Full | Knapsack, edit distance. LCS may not be taught on its own. |
| 93 | A | Algorithms and Data Structures | Complexity | B15 | Full | Big-O here; P and NP in B17. |
| 94 | B | Neural Networks and Machine Learning | Basic learning | B18 | Partial | Gradient descent is there; the classic perceptron is passed over briefly. |
| 95 | B | Neural Networks and Machine Learning | Loss surface | B18 | Full | — |
| 96 | B | Neural Networks and Machine Learning | Network structure | B18 | Full | — |
| 97 | B | Neural Networks and Machine Learning | Backpropagation | B18 | Full | — |
| 98 | B | Neural Networks and Machine Learning | Output layer | B18 | Full | — |
| 99 | B | Neural Networks and Machine Learning | Classical methods | B19 | Full | — |
| 100 | B | Neural Networks and Machine Learning | PCA | B19 | Full | — |
| 101 | B | Neural Networks and Machine Learning | Overfitting | B19 | Full | — |
| 102 | B | Neural Networks and Machine Learning | Images | B18 | Full | — |
| 103 | B | Neural Networks and Machine Learning | Language models | B18 | Full | — |
| 104 | B | Signal Processing and Fourier Analysis | Fourier series | B20 | Full | — |
| 105 | B | Signal Processing and Fourier Analysis | Epicycles | — | Gap | Drawing with epicycles is not in textbooks; the Fourier basics are in B20. |
| 106 | B | Signal Processing and Fourier Analysis | Sampling | B20 | Full | — |
| 107 | B | Signal Processing and Fourier Analysis | Convolution and filtering | B20 | Full | — |
| 108 | B | Differential Equations | Direction fields | B21 | Full | — |
| 109 | B | Differential Equations | Basic models | B21 | Full | — |
| 110 | B | Differential Equations | Phase space | B21 | Full | — |
| 111 | B | Differential Equations | Euler's method | B21 | Full | — |
| 112 | B | Multivariable Calculus | Partial derivatives and the gradient | B03 | Full | — |
| 113 | B | Numerical Analysis and Optimization | Root finding | B22 | Full | — |
| 114 | B | Numerical Analysis and Optimization | Numerical integration | B22 | Full | — |
| 115 | B | Numerical Analysis and Optimization | Optimization | B23 | Full | — |
| 116 | B | Information Theory, Coding and Cryptography | Information | B24 | Full | — |
| 117 | B | Information Theory, Coding and Cryptography | Error detection | B24 | Full | — |
| 118 | B | Information Theory, Coding and Cryptography | Classical ciphers | B25 | Full | — |
| 119 | B | Information Theory, Coding and Cryptography | Public key | B25 | Full | — |
| 120 | B | Theory of Computation and Digital Logic | Logic circuits | B26 | Full | — |
| 121 | B | Theory of Computation and Digital Logic | Number representation | B26 | Partial | Binary, hexadecimal and two's complement are there; floating point is weak. |
| 122 | B | Theory of Computation and Digital Logic | Models of computation | B17 | Full | — |
| 123 | B | Abstract Algebra | Symmetry groups | B10 | Full | — |
| 124 | B | Abstract Algebra | Cayley tables | B10 | Full | — |
| 125 | B | Abstract Algebra | Cyclic groups | B10 | Full | — |
| 126 | B | Abstract Algebra | Permutations | B10 | Full | — |
| 127 | B | Abstract Algebra | Subgroups and Lagrange | B10 | Full | — |
| 128 | B | Abstract Algebra | Finite fields | B10 | Full | — |
| 129 | B | Puzzles and Recreational Mathematics | Moser's circle problem | — | Gap | No free book found for Moser's circle problem. |
| 130 | B | Puzzles and Recreational Mathematics | The chessboard | — | Gap | No free book found for the mutilated chessboard. |
| 131 | B | Puzzles and Recreational Mathematics | Classic puzzles | B28 | Partial | Josephus and Hanoi are there; burning two ropes is not. |
| 132 | B | Puzzles and Recreational Mathematics | Proofs without words | — | Gap | Proofs Without Words (Nelsen) is not free. |
| 133 | B | Computer Graphics | Bézier curves | B29 | Full | — |
| 134 | B | Computer Graphics | Rasterization | — | Gap | No free textbook found for Bresenham; lecture notes exist. |
| 135 | C | Biology (Mathematical Models) | Population | B30 | Full | — |
| 136 | C | Biology (Mathematical Models) | Predator-prey | B30 | Full | — |
| 137 | C | Biology (Mathematical Models) | Epidemics | B30 | Full | — |
| 138 | C | Biology (Mathematical Models) | Genetics | B30 | Partial | Diploid genetics is there; Hardy-Weinberg is not named in a title. |
| 139 | C | Biology (Mathematical Models) | Bioinformatics | B30 | Full | — |
| 140 | C | Chemistry (Quantitative) | Kinetics | B31 | Full | — |
| 141 | C | Chemistry (Quantitative) | Acids and bases | B31 | Full | — |
| 142 | C | Chemistry (Quantitative) | Gases | B31 | Full | — |
| 143 | C | Chemistry (Quantitative) | Pharmacokinetics | B02 | Partial | No separate book; its mathematics is the geometric series (B02). |
| 144 | C | Engineering | Control | B32 | Full | — |
| 145 | C | Engineering | Statics | B33 | Full | — |
| 146 | C | Engineering | Mechanisms | B12 | Partial | Pulleys and Hooke's law are there; gear ratios are weak. |
| 147 | C | Engineering | Electrical | B27 | Full | — |
| 148 | C | Economics and Game Theory | Money and markets | B34 | Full | Supply and demand. Compound interest is in B01. |
| 149 | C | Economics and Game Theory | Game theory | B35 | Full | — |
| 150 | C | Economics and Game Theory | Decision making | B05 | Full | — |
| 151 | D | Linear Algebra | 3D transformations | B04 | Full | — |
| 152 | D | Linear Algebra | Cross product | B03 | Full | — |
| 153 | D | Linear Algebra | 3×3 determinant | B04 | Full | — |
| 154 | D | Linear Algebra | Planes | B04 | Full | — |
| 155 | D | Multivariable Calculus | Surfaces | B03 | Full | — |
| 156 | D | Multivariable Calculus | Multiple integrals | B03 | Full | — |
| 157 | D | Calculus | Solids of revolution | B01 | Full | — |
| 158 | D | Multivariable Calculus | Vector calculus | B03 | Full | — |
| 159 | D | Geometry and Trigonometry | Solids | B01 | Partial | Volumes are in B01; why there are exactly 5 Platonic solids is in B09 (planar graphs). |
| 160 | D | Geometry and Trigonometry | Surface area of a sphere | B01 | Full | The sphere through the area of a surface of revolution. |
| 161 | D | Physics: Electricity and Magnetism | Electromagnetic waves | B13 | Full | — |
| 162 | D | Physics: Classical Mechanics | Angular momentum | B12 | Full | — |
| 163 | D | Abstract Algebra | Rubik's cube | — | Gap | No free book chosen for the Rubik's cube and group theory. |
| 164 | D | Dynamical Systems | Lorenz attractor | B21 | Full | — |
| 165 | D | Other | Quaternions, crystal structures | — | Gap | No book chosen for quaternions and crystal structures. |

## 6. The 8 topics without a book

| No | Topic | Why |
|---|---|---|
| 46 | Inequalities (geometric proof of AM-GM) | No suitable free book found. |
| 105 | Epicycles | Not in textbooks. The Fourier basics are in B20. |
| 129 | Moser's circle problem | No free book found. |
| 130 | Mutilated chessboard | No free book found. |
| 132 | Proofs without words | The known book (Nelsen) is not free. |
| 134 | Rasterization (Bresenham) | No free textbook found. University lecture notes exist. |
| 163 | Rubik's cube | No free book chosen. |
| 165 | Quaternions, crystal structures | No book chosen. |

Most of these topics are puzzles or single-video topics. Textbooks either do not cover them, or the books that cover them are not free.

## 7. Not verified (caution)

- The books' contents were checked in general: tables of contents, publisher pages and open-textbook libraries were searched. But not every subtopic was searched inside the books one by one.
- For these topics we are not sure the subtopic is in the book. They are marked "may" in the Note column:
  - 27 π by Monte Carlo (B05)
  - 92 LCS (B15)
  - 138 Hardy-Weinberg (B30)
- The Lorenz attractor in B21 (164): it was verified that the book has a "Chaos" chapter. That the Lorenz system is taught in that chapter is a guess.
- The links were checked in December 2026. Some author pages may move over time.
- No chapter numbers. If needed, open the book and look; do not write them from a guess.

## 8. Files and where they are

- **Claude Sheet (online table):** "Free English book list for the scope topics"
  https://claude.ai/artifact/2pn6xTr7jnNiQgxphAqcoA
  It has two tabs: books and topic mapping. Same content as sections 4 and 5 of this file (in Turkish). For now only its owner can open the sheet. It must be shared for the teammate to see it.
- **This md file:** The readable form of the same content, and the explanation of the decisions.
- Source file: the project's `kapsam_konular.xlsx`. Topic numbers and names were taken from it.

## 9. Open items / possible next steps

These are proposals; nothing was decided:

1. Whether to save this list into the project (into `proje_hafizasi.md`, or as a separate note).
2. Whether to look for non-book sources (lecture notes, papers) for the 8 gap topics.
3. Whether to add a second book for the partial topics. If so, the no-overlap rule loosens a little.
4. How the books are used in the pipeline was not discussed yet. For example: are they given to the Planner as a source? Do not assume this without asking the user.

## 10. Big test set (added 14 December 2026)

The team asked for a large test on books whose pictures they can judge themselves (computer
engineering students), plus high-school biology/chemistry and one chess book for something
different. These books are not tied to the 165 scope topics (no topic numbers).

| Code | Book | Author(s) | Topics (No) | Access | License | Link |
|---|---|---|---|---|---|---|
| B36 | Introduction to Computer Science | Jean-Claude Franchitti et al. (OpenStax) | — | Free PDF + web | CC BY 4.0 | https://openstax.org/details/books/introduction-computer-science |
| B37 | Algorithms | Jeff Erickson | — | Free PDF | CC BY 4.0 | https://jeffe.cs.illinois.edu/teaching/algorithms/ |
| B38 | Operating Systems: Three Easy Pieces | Remzi H. Arpaci-Dusseau, Andrea C. Arpaci-Dusseau | — | Free chapter PDFs, joined by scripts/build_books.py | Free online book (copyright the authors) | https://pages.cs.wisc.edu/~remzi/OSTEP/ |
| B39 | An Introduction to Computer Networks | Peter L. Dordal | — | Free PDF + web | CC BY-NC-ND | https://intronetworks.cs.luc.edu/ |
| B40 | Biology for AP Courses | Julianne Zedalis, John Eggebrecht (OpenStax) | — | Free PDF + web | CC BY 4.0 | https://openstax.org/details/books/biology-ap-courses |
| B41 | Chess Fundamentals | José Raúl Capablanca | — | Gutenberg HTML printed to PDF by scripts/build_books.py | Public domain (Project Gutenberg #33870) | https://www.gutenberg.org/ebooks/33870 |

The test folder `books/big-test/` holds links to these six and to seven books of section 4
that the team can also judge: B09 (discrete math), B15 (competitive programming), B16 (data
structures), B17 (theory of computation), B25 (cryptography), B26 (digital circuits) and B31
(Chemistry 2e, the OpenStax book used for AP Chemistry). Run it with
`./irbench.sh start --folder books/big-test`.

Notes:
- B41 uses the old descriptive chess notation (K - Q 4) and its board diagrams are pictures; the
  generator sees only the text.
- Not taken: a computer architecture book. Sarangi's "Basic Computer Architecture" (free PDF,
  CC BY-ND 4.0) fits, but its site's certificate fails for automatic download: get it by hand
  from https://www.cse.iitd.ac.in/~srsarangi/archbooksoft.html if wanted. Dive into Systems has
  no PDF. B36 has chapters on hardware, operating systems and networks.
- Not taken: high-school chemistry books from opentextbc.ca (the site blocks automatic
  downloads); B31 is used instead.
