#include <iostream>
#include <string>
using namespace std;

int main() {
    int state, event;
    cin >> state >> event;
    if (event == 1) state = 0;
    else if (state < 2) state++;
    cout << state;
}
