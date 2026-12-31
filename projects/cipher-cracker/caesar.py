words = set(open("words.txt").read().split())

alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
decode = input('Input garbled message:\n').upper()
idk = 0
amountoftrue = 0
wordsacrifice = ''
table = []
theword = ''
biggest = -99
theshift = 0

wordss = decode.split(' ')

while idk < 26:

    idk += 1
    wordsacrifice = ''
    for i in range(len(decode)):

        if (alphabet.find(decode[i])) == -1:
            print(decode[i], end = '')
            wordsacrifice += decode[i]
        else:
            cipher = ((alphabet.find(decode[i]))-idk)
            wordsacrifice += alphabet[cipher]
            print(alphabet[cipher], end ='')

    print('')
    wordss = wordsacrifice.split(' ')
    amountoftrue = 0
    
    for i in range(len(wordss)):
        if wordss[i].strip('.,!?').lower() in words:
            amountoftrue +=1

    table.append([wordsacrifice, amountoftrue, idk])

    for r in range(len(table)):
        if table[r][1] > biggest:
            biggest = table[r][1]
            theword = table[r][0]
            theshift = table[r][2]

print('\nCipher of', theshift)
print(theword)
