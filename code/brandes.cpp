/**
 * Exact Brandes unweighted normalized betweenness centrality (undirected graph).
 * Normalization denominator: (n - 1) * (n - 2) for n > 2, matching NetworkX's
 * normalized undirected shortest-path betweenness convention (multiplied by 2 internally
 * in undirected accumulation and divided by (n - 1)(n - 2)).
 *
 * Reads from stdin:
 *   n m
 *   u_0 v_0
 *   ...
 *   u_{m-1} v_{m-1}
 * Writes n floating-point centrality values (one per line) to stdout.
 */
#include <iomanip>
#include <iostream>
#include <queue>
#include <vector>

using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    if (!(cin >> n >> m)) {
        return 1;
    }

    vector<vector<int>> adj(n);
    for (int i = 0, u, v; i < m; ++i) {
        cin >> u >> v;
        adj[u].push_back(v);
        adj[v].push_back(u);
    }

    vector<double> centrality(n, 0.0);
    for (int s = 0; s < n; ++s) {
        vector<vector<int>> pred(n);
        vector<int> dist(n, -1);
        vector<int> order;
        order.reserve(n);
        vector<double> sigma(n, 0.0);
        vector<double> dep(n, 0.0);
        queue<int> q;

        sigma[s] = 1.0;
        dist[s] = 0;
        q.push(s);

        while (!q.empty()) {
            int v = q.front();
            q.pop();
            order.push_back(v);
            for (int w : adj[v]) {
                if (dist[w] < 0) {
                    q.push(w);
                    dist[w] = dist[v] + 1;
                }
                if (dist[w] == dist[v] + 1) {
                    sigma[w] += sigma[v];
                    pred[w].push_back(v);
                }
            }
        }

        for (int k = static_cast<int>(order.size()) - 1; k >= 0; --k) {
            int w = order[k];
            for (int v : pred[w]) {
                dep[v] += (sigma[v] / sigma[w]) * (1.0 + dep[w]);
            }
            if (w != s) {
                centrality[w] += dep[w];
            }
        }
    }

    double denom = n > 2 ? static_cast<double>(n - 1) * static_cast<double>(n - 2) : 1.0;
    cout << setprecision(17);
    for (double x : centrality) {
        cout << x / denom << "\n";
    }
    return 0;
}
