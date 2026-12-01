---
layout: home
permalink: index.html

# Please update this with your repository name and title
repository-name: e19-4yp-NLP-Driven-IBN-Layered-Architecture-for-SDNs
title: NLP driven Intent-Based Network Layered Architecture for Software Defined Networks
---

[comment]: # "This is the standard layout for the project, but you can clean this and use your own template"

# NLP Driven Intent-Based Networking layered architecture for Software Defined Networks

#### Team

- e19409, Udugamasooriya D.P., [email](mailto:e19409@eng.pdn.ac.lk)
- e19413, Viduranga G.G.N., [email](mailto:e19413@eng.pdn.ac.lk)
- e19446, Wijerathna I.M.K.D.I. , [email](mailto:e19446@eng.pdn.ac.lk)

#### Supervisors

- Dr. Suneth Namal Karunarathna, [email](mailto:namal@eng.pdn.ac.lk)

#### Table of content

1. [Abstract](#abstract)
2. [Related works](#related-works)
3. [Methodology](#methodology)
4. [Experiment Setup and Implementation](#experiment-setup-and-implementation)
5. [Results and Analysis](#results-and-analysis)
6. [Conclusion](#conclusion)
7. [Publications](#publications)
8. [Links](#links)

---

<!-- 
DELETE THIS SAMPLE before publishing to GitHub Pages !!!
This is a sample image, to show how to add images to your page. To learn more options, please refer [this](https://projects.ce.pdn.ac.lk/docs/faq/how-to-add-an-image/)
![Sample Image](./images/sample.png) 
-->


## Abstract
Networking has undergone a significant transformation—from manually configured systems to Software-Defined Networking (SDN), and more recently, toward automation-centric architectures. SDN revolutionized network management by decoupling the control and data planes, enabling dynamic, programmable infrastructures. However, as network demands and business goals evolve, automation alone is no longer sufficient. This has led to the emergence of Intent-Based Networking (IBN), which allows administrators to define high-level business intents that are automatically translated into actionable network policies.

This project proposes an innovative NLP-driven intent-based networking architecture layered over SDN, aiming to streamline the translation of human-readable intents into machine-executable configurations. By integrating advanced Natural Language Processing (NLP) techniques with machine learning (ML) methods, the architecture tackles core challenges such as accurate intent interpretation, conflict resolution, and dynamic policy optimization through threshold tuning. Evaluated within a controlled SDN environment, the proposed framework aspires to enhance network management efficiency, improve operational performance, and accelerate the transition toward truly autonomous and intent-aware networking systems.

## Related works

![Evolution-of-Networking-From-Tradition-to-SDN-to-IBN](images/evolution.png)

As illustrated in the image above (source: [Juniper Networks](https://www.juniper.net/us/en/research-topics/what-is-intent-based-networking.html)), networking has come a long way—from fully manual configurations to semiautomated approaches, then to software-defined networking (SDN), and more recently toward automation-centric architectures. While SDN introduced centralized programmability and control, it still required explicit rules and lacked the ability to understand and adapt to changing business-level intents.

With networks becoming more dynamic and business requirements evolving rapidly, the limitations of SDN gave rise to the need for Intent-Based Networking (IBN)—a paradigm that allows administrators to express what they want the network to achieve, rather than how it should be done. This shift was driven by the demand for systems that can automatically translate high-level business goals into network policies and adapt in real-time.

![IBN-Related-Work-Summary](images/related-work-summary.png)

Recent research has focused on advancing this next evolutionary stage in networking—IBN—by integrating Natural Language Processing (NLP), Large Language Models (LLMs), Machine Learning (ML), and Artificial Intelligence (AI). These technologies enhance the IBN frameworks by improving policy translation, real-time automation, and intelligent optimization of network behavior.

Early frameworks like ONOS introduced basic intent abstraction, allowing users to define high-level objectives. Over time, architectures such as the IBN-Virtualization Platform extended support for multi-tenant environments and introduced conflict resolution mechanisms. Other specialized systems like VISCR addressed IoT-specific intent management, while Hey Lumi introduced voice/NLP-based network configuration. The Open SDN Framework (OSDF) further enabled hybrid policies combining high-level and low-level rules.

![IBN-Frameworks-Overview](images/ibn-frameworks.png)

To interpret and enforce user intents more effectively, various models now incorporate NLP techniques like Named Entity Recognition (NER) and intent classification, as well as LLMs for more human-like parsing and interaction. Some systems employ intent compilers to translate parsed intents into low-level flow rules, while others use gradient-based optimizers and policy learning agents to dynamically negotiate and deploy feasible configurations.

Moreover, AI-driven agents have been introduced for traffic classification, routing decisions, and delay prediction. Examples include using Deep Deterministic Policy Gradient (DDPG) algorithms and Artificial Neural Networks (ANNs) for intelligent, adaptive decision-making. These advancements reflect a broader movement toward truly autonomous networks.

Finally, to support monitoring and visibility in IBN systems, research has explored telemetry frameworks such as In-band Network Telemetry (INT), SDNMP, and ONOS-Aware, which extend traditional monitoring to match SDN and IBN's dynamic nature.

Together, these related works demonstrate a significant leap in how networks can self-operate, adapt, and align with business goals, marking the transition into fully intent-driven infrastructures.

## Methodology

#### System Overview
The proposed system integrates AI-driven intent recognition with SDN (Software Defined Networking) to create an intelligent and adaptive networking framework. The architecture interprets natural language user intents, processes them through multiple intelligent layers, and dynamically enforces them using SDN controllers and programmable middleboxes.

![High-Level-Overview-of-the-System](images/system-overview.png)

#### High-Level Design
To provide a comprehensive understanding of the proposed Intent-Based Networking (IBN) Architecture, the following high-level design diagram illustrates the key components and their interactions:

![Proposed NLP-Driven IBN Layered Architecture](images/architecture-design.png)

This architecture consists of multiple layers, each responsible for processing and enforcing user-defined intents within an SDN-driven environment. The data flow begins with natural language input and ends with policy enforcement and feedback loops, ensuring adaptability and optimization.

#### High-Level Architecture

![NLP-Driven IBN Layered High Level Architecture](images/sys_archi_v2.png)

#### Module Breakdown
The proposed IBN Architecture comprises the following key modules:

1. **User Intent Layer**  
   - Serves as the entry point for defining network policies in natural language.
   - Preprocesses user input and forwards it to NLP layers.

2. **Knowledge Retrieval and Contextualization Layer**  
   This layer retrieves and contextualizes relevant network knowledge to support accurate interpretation and translation of user intents into network configurations. It consists of the following components:

   - Knowledge Base: Maintains a collection of predefined natural language network intents and their corresponding network configurations. Intent descriptions are converted into vector embeddings using Sentence Transformers and indexed using FAISS to enable semantic similarity-based retrieval.
   - Intent Retriever: Converts incoming user intents into vector embeddings and retrieves the top-k most semantically similar intent-configuration pairs from the knowledge base.
   - Context Reranker: Employs a cross-encoder model to evaluate the relevance of retrieved examples against the original user intent and reranks them to provide more relevant contextual information to the configuration generator.
   - ACL Retriever: Retrieves existing Access Control List (ACL) rules relevant to the requested intent. This enables the system to consider previously enforced access policies and identify potential conflicts when generating new network configurations.
   - Network Telemetry Retriever: Retrieves current network performance metrics and operational state, providing real-time network context for configuration generation and parameter selection.
   - Reasoning and Network Configuration Generator: Combines the original user intent with retrieved intent-configuration examples, reranked contexts, existing ACL rules, and network telemetry. These inputs are provided to an LLM, which generates structured network configurations according to a predefined JSON schema. Reasoning constraints are incorporated to ensure that generated configurations remain consistent with the user intent and available network information.
   - Feedback Refinement Pipeline: Incorporates user corrections and feedback to continuously improve the knowledge base. Corrected configurations can be processed and stored as additional intent-configuration examples, improving the system's ability to handle future network requests.

4. **Structured Intent Generation Layer**  
   - Uses Large Language Models (LLMs) to map extracted entities to predefined network policy templates.
   - Generates structured policies in formats such as YAML or JSON for validation before enforcement.

5. **Policy Optimization Layer**  
   - Employs Machine Learning (ML) and Reinforcement Learning (RL) to optimize policy parameters dynamically.
   - Utilizes real-time telemetry data for continuous network efficiency improvements.

6. **Intent Enforcement Layer**  
   - Translates optimized policies into SDN-compatible rules, including flow rules, routing configurations, QoS policies, and ACL rules.
   - Pushes structured policies to the SDN controller for enforcement.

7. **Control Layer**  
   - Houses the SDN controller for executing intent-driven policies.
   - Collects real-time performance metrics through the Southbound Interface (SBI).
   - Provides telemetry feedback to ML/NLP layers for improved decision-making.

8. **Middlebox Layer**  
   - Fine-tunes network configurations within programmable middleboxes.
   - Resolves conflicts before final enforcement and feeds telemetry data back to ML/RL modules for continuous refinement.

The architecture incorporates multiple feedback loops, enabling continuous refinement of network policies and ensuring alignment with real-time network conditions.
**To achieve this, we follow the Design Science Research (DSR) methodology, which supports a mixed-method approach (qualitative and quantitative) and facilitates iterative improvements through interactive refinement.**



## Experiment Setup and Implementation

### Emulation Setup and Topologies
To validate the proposed system, a network emulation environment is built using SDN-controlled topologies with automated traffic generation.

#### Key Technologies Used
- **NLP Model (DeepSeek, GPT, LLaMA):** For Natural Language Understanding (NLU). DeepSeek is preferred due to its reasoning capabilities and open-source flexibility.
- **Few-Shot Learning for Intent Extraction:** Enables complex user intent interpretation with minimal training data.
- **Reinforcement Learning (RL) for Policy Tuning:** Optimizes policy selection based on feedback from the emulated network environment.
- **Mininet/Containernet/P4 for Emulation:**
  - Mininet and Containernet provide scalable virtualized environments.
  - P4 enables Inband Network Telemetry (INT) monitoring for real-time visibility into network performance.
- **SDN Controllers (ONOS, OpenDaylight):**
  - ONOS is preferred due to its robust API support.
  - OpenDaylight is considered for performance comparisons.

#### High-Level Implementation Plan

![High-Level Implementation Plan](images/implementation-plan.png)

1. **User Intent Processing & Policy Generation**  
   - Users interact with a Chatbot UI and Monitoring Dashboard.
   - The NLP Server (DeepSeek/GPT/LLaMA) converts natural language prompts into structured network policies.
   - Policies are validated and stored in a backend server with a database.

2. **Intent Execution in Emulated SDN Topologies**  
   - The SDN Controllers (ONOS/OpenDaylight) enforce generated policies.
   - The system is tested on the following topologies:
     - **Collapsed Core:** Suitable for small networks with limited scalability.
     - **Spine-Leaf:** Used in large organizations for high availability and fault tolerance.
     - **Fat Tree:** Designed for high-performance computing environments and large scale complex networks.

3. **Real-Time Policy Adjustment Using ML & RL**  
   - A Machine Learning Engine predicts optimal QoS configurations based on telemetry feedback.
   - Reinforcement Learning dynamically refines policy parameters.

The implementation is designed to ensure scalability, adaptability, and efficiency in intent-based SDN environments.

## Results and Analysis

### 1. Configuration Generation Performance

The configuration generation performance was evaluated using Pass@1 scores across different network intent types, comparing four LLMs under two generation approaches: Raw (without retrieval-augmented context) and RAG (with retrieval-augmented generation).

**Table 1. Pass@1 Scores by Intent Type, Model, and Generation Method**

| Intent Type | Claude Opus 4.5 (Raw) | Claude Opus 4.5 (RAG) | GPT 5.4 (Raw) | GPT 5.4 (RAG) | Gemini 2.5 Pro (Raw) | Gemini 2.5 Pro (RAG) | DeepSeek v3.2 (Raw) | DeepSeek v3.2 (RAG) |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|
| QoS (basic) | 0% | 0% | 30% | 100% | 90% | 100% | 50% | 50% |
| QoS (voip) | 0% | 20% | 90% | 100% | 80% | 100% | 40% | 100% |
| QoS (web) | 0% | 50% | 90% | 90% | 90% | 90% | 40% | 80% |
| QoS (ftp) | 0% | 100% | 80% | 100% | 60% | 100% | 10% | 60% |
| ACL (http-deny) | 100% | 100% | 100% | 100% | 100% | 100% | 80% | 90% |
| ACL (voip-deny) | 100% | 100% | 70% | 100% | 100% | 100% | 80% | 90% |
| ACL (voip-allow) | 0% | 40% | 0% | 70% | 10% | 60% | 0% | 0% |
| **Average** | **29%** | **59%** | **66%** | **94%** | **76%** | **93%** | **43%** | **67%** |

### 2. Network Configuration Deployment Time

Deployment time was evaluated across three network topology configurations: Collapsed Core, Spine Leaf, and Fat Tree. The evaluation considers different natural language intents belonging to Logs, QoS, and ACL categories.

**Table 2. Deployment Time Breakdown by Intent Type and Topology Complexity (seconds)**

| Intent Type | Natural Language Intent | Collapsed Core (s) | Spine Leaf (s) | Fat Tree (s) | Average per Intent (s) | Average per Intent Type (s) |
|:---|:---|---:|---:|---:|---:|---:|
| Logs | Track any unusual activity on our Database servers for past 30 minutes. | 0.726 | 1.034 | 1.317 | 1.026 | 1.111 |
| Logs | Monitor last five minutes of CPU usage of all hosts. | 0.728 | 1.338 | 1.241 | 1.102 | |
| Logs | Give me an overview of Network throughput of the network for last 24 hours. | 0.817 | 1.226 | 1.569 | 1.204 | |
| QoS | I wanna lower the priority of SSH traffic in the network. | 5.691 | 10.833 | 24.014 | 13.513 | 10.567 |
| QoS | Prioritize http traffic from now on. | 4.094 | 7.689 | 22.189 | 11.324 | |
| QoS | Don't give file transfers too much or too little priority, just keep it balanced. | 3.528 | 7.131 | 9.933 | 6.864 | |
| ACL | Lets block all HTTP traffic headed to web server at 192.168.0.1, no exceptions. | 0.196 | 0.367 | 0.446 | 0.336 | 0.234 |
| ACL | Voice calls should be blocked. Sip server at 192.168.1.1 | 0.174 | 0.222 | 0.218 | 0.205 | |
| ACL | Allow all audio calls | 0.155 | 0.165 | 0.164 | 0.160 | |
| **Average per Topology (s)** | | **1.790** | **3.334** | **6.788** | | |

### 3. Key Observations

- **Impact of RAG:** Retrieval-augmented generation improves the average Pass@1 scores across all evaluated models. GPT 5.4 achieves the highest average score of 94% with RAG, followed closely by Gemini 2.5 Pro at 93%.
- **Model Performance:** GPT 5.4 and Gemini 2.5 Pro demonstrate the strongest overall configuration generation performance when supported by retrieved contextual information.
- **Topology Complexity:** Average deployment time increases with topology complexity, from 1.790 seconds for Collapsed Core to 3.334 seconds for Spine Leaf and 6.788 seconds for Fat Tree.
- **Intent Complexity:** ACL configurations have the lowest average deployment time (0.234 seconds), followed by Logs (1.111 seconds), while QoS configurations require the highest average deployment time (10.567 seconds).

## Conclusion
The transition from Software-Defined Networking (SDN) to Intent-Based Networking (IBN) has significantly improved the scalability, automation, and adaptability of modern network infrastructures. However, existing IBN frameworks still face challenges such as intent ambiguity, limited contextual understanding, and insufficient adaptability to evolving network demands.

Our proposed architecture, integrated with a user-friendly chatbot interface and the ONOS SDN controller, addresses these limitations by leveraging advanced Large Language Models (LLMs) and an Agentic RAG-based approach. This improves the interpretation of high-level user intents while increasing the transparency of decision-making.

The effectiveness of the proposed system was validated through a comprehensive testbed comprising multiple network topologies designed to reflect real-world scenarios with diverse traffic patterns and service requirements. The results demonstrate that the proposed Agentic RAG-based IBN architecture provides intuitive and efficient network management aligned with business goals.

Future work will focus on enabling direct flow rule generation for network control without relying on SDN vendor-specific frameworks, optimizing network configurations using dedicated Machine Learning (ML) models, and extending support for legacy network devices.

## Publications
Stay tuned — our research papers and publications will be listed here once published.


[//]: # "Note: Uncomment each once you uploaded the files to the repository"

<!-- 1. [Semester 7 report](./) -->
<!-- 2. [Semester 7 slides](./) -->
<!-- 3. [Semester 8 report](./) -->
<!-- 4. [Semester 8 slides](./) -->
<!-- 5. Author 1, Author 2 and Author 3 "Research paper title" (2021). [PDF](./). -->


## Links

[//]: # ( NOTE: EDIT THIS LINKS WITH YOUR REPO DETAILS )

- [Project Repository](https://github.com/cepdnaclk/e19-4yp-NLP-Driven-IBN-Layered-Architecture-for-SDNs)
- [Project Page](https://cepdnaclk.github.io/e19-4yp-NLP-Driven-IBN-Layered-Architecture-for-SDNs/)
- [Department of Computer Engineering](http://www.ce.pdn.ac.lk/)
- [University of Peradeniya](https://eng.pdn.ac.lk/)

[//]: # "Please refer this to learn more about Markdown syntax"
[//]: # "https://github.com/adam-p/markdown-here/wiki/Markdown-Cheatsheet"
