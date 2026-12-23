"""Les grandes cryptomonnaies expliquées en français (étape 67) : CoinGecko les décrit surtout en anglais, ou
pour des spécialistes.

Des textes écrits pour le site, courts, avec seulement des faits qui ne changent pas : qui l'a créée, à quoi elle sert, comment
elle est émise, ce qu'il faut savoir avant de s'y intéresser. La clé est l'identifiant CoinGecko.
"""

NOTES: dict[str, str] = {
    "bitcoin": "La première cryptomonnaie, lancée en janvier 2009 par une personne ou un groupe resté anonyme, Satoshi Nakamoto. "
               "Elle permet d'envoyer de l'argent d'une personne à une autre sans passer par une banque.\n\n"
               "Les transactions sont inscrites dans un registre public, la blockchain, tenu par des milliers d'ordinateurs. Ceux qui le "
               "sécurisent, les mineurs, dépensent de l'électricité et sont payés en bitcoins : c'est la preuve de travail.\n\n"
               "Il n'y en aura jamais plus de 21 millions. La récompense des mineurs est divisée par deux tous les quatre ans environ : "
               "c'est le halving. Cette rareté lui vaut souvent la comparaison avec l'or, mais son cours varie beaucoup plus.",
    "ethereum": "Une blockchain lancée en 2015, imaginée par Vitalik Buterin. Sa monnaie s'appelle l'ether (ETH).\n\n"
                "Sa particularité : on peut y faire tourner des programmes, les contrats intelligents. Des prêts, des échanges, des jetons et des "
                "stablecoins fonctionnent dessus, et chaque opération se paie en ether.\n\n"
                "Depuis septembre 2022, elle n'utilise plus de mineurs : des participants bloquent leurs ethers pour valider les "
                "transactions (la preuve d'enjeu), ce qui a réduit sa consommation d'électricité de plus de 99 %.",
    "tether": "Un stablecoin : une cryptomonnaie conçue pour valoir toujours un dollar. Il est émis depuis 2014 par la société Tether.\n\n"
              "Pour chaque USDT en circulation, l'émetteur dit détenir l'équivalent en réserves, surtout des obligations de l'État américain. Il sert à "
              "passer d'une cryptomonnaie à l'autre sans revenir en dollars.\n\n"
              "Son risque n'est pas la variation de cours mais l'émetteur : tout repose sur la qualité de ses réserves.",
    "usd-coin": "Un stablecoin qui vise la parité avec le dollar, lancé en 2018 et émis par la société américaine Circle.\n\n"
                "Ses réserves sont gardées en liquidités et en obligations d'État américaines à court terme. En mars 2023, il est descendu un moment "
                "sous 0,90 dollar, quand une banque qui gardait une partie de ses réserves a fait faillite, avant de retrouver sa parité.",
    "ripple": "Le XRP est la monnaie du XRP Ledger, un réseau lancé en 2012 pour envoyer de l'argent d'un pays à l'autre en quelques secondes. "
              "L'entreprise Ripple, qui le développe en partie, en détient une grande quantité.\n\n"
              "Les 100 milliards de jetons ont été créés dès le départ : il n'y a pas de minage.",
    "binancecoin": "Le BNB a été créé en 2017 par Binance, une des plus grandes plateformes d'échange. Il donne des réductions sur ses frais et paie "
                   "les opérations sur sa blockchain, BNB Chain.\n\n"
                   "Une partie des jetons est régulièrement détruite pour en réduire le nombre. Son sort reste lié à celui de Binance.",
    "solana": "Une blockchain lancée en 2020, pensée pour être rapide et peu chère : une opération coûte en général bien moins d'un centime. Sa monnaie est "
              "le SOL.\n\n"
              "Elle sert aux échanges décentralisés, aux paiements et à beaucoup de « memecoins ». Elle a connu plusieurs pannes générales "
              "dans ses premières années.",
    "dogecoin": "Créé en décembre 2013 par deux ingénieurs, comme une blague inspirée du mème du chien Shiba Inu. C'est le premier des « memecoins ».\n\n"
                "Contrairement au bitcoin, son nombre n'est pas limité : 5 milliards de nouveaux jetons sont créés chaque année. Son cours dépend surtout "
                "de sa popularité, et peut bouger très fort après un simple message sur les réseaux.",
    "cardano": "Une blockchain lancée en 2017 par Charles Hoskinson, un des cofondateurs d'Ethereum. Sa monnaie, l'ADA, doit son nom à la "
               "mathématicienne Ada Lovelace.\n\n"
               "Elle fonctionne par preuve d'enjeu et avance à partir de travaux de recherche publiés, ce qui la rend prudente mais lente à évoluer. Il n'y "
               "aura pas plus de 45 milliards d'ADA.",
    "tron": "Une blockchain fondée en 2017 par Justin Sun. Sa monnaie est le TRX.\n\n"
            "Elle sert surtout à envoyer des stablecoins à bas coût : une grande partie des USDT du monde circule dessus.",
    "chainlink": "Un réseau qui apporte aux blockchains des informations du monde réel, comme le cours d'une action ou d'une monnaie : on parle d'« oracle ». "
                 "Sans lui, un contrat intelligent ne voit que ce qui se passe sur sa propre blockchain.\n\n"
                 "Le jeton LINK, lancé en 2017, paie ceux qui fournissent ces données.",
    "litecoin": "Créé en 2011 par Charlie Lee, un ancien ingénieur de Google, à partir du code du bitcoin. Les blocs y sont validés quatre fois plus vite, "
                "toutes les 2 minutes 30 environ.\n\nIl y en aura 84 millions au maximum, quatre fois plus que de bitcoins.",
    "avalanche-2": "Une blockchain lancée en 2020 par Ava Labs, connue pour valider les transactions en une ou deux secondes. Sa monnaie est l'AVAX.\n\n"
                   "Les entreprises et les projets peuvent y créer leur propre réseau, avec leurs règles. Le nombre d'AVAX est limité à 720 millions.",
    "polkadot": "Un réseau lancé en 2020 par Gavin Wood, cofondateur d'Ethereum, pour relier plusieurs blockchains et les faire communiquer entre elles.\n\n"
                "Sa monnaie, le DOT, sert à sécuriser l'ensemble et à voter sur ses évolutions.",
}
