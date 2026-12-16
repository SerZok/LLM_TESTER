#include <iostream>
#include <string>
using namespace std;

int main() {
    int stock, incoming, order;
    cin >> stock >> incoming >> order;
    int available = stock + incoming;
    if (available >= order) cout << available - order;
    else cout << "SHORT";
}
