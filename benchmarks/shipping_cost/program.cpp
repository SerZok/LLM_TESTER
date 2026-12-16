#include <iostream>
#include <string>
using namespace std;

int main() {
    int weight, distance;
    cin >> weight >> distance;
    int cost = 100;
    if (weight >= 10) cost += 50;
    if (distance > 100) cost += 80;
    cout << cost;
}
